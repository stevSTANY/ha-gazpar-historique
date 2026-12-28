"""Copie régulière des jours connus de Gazpar vers le disque et les statistiques."""
from __future__ import annotations

from datetime import date, datetime, time
import logging
from typing import Any

from aiohttp import ClientError, ClientTimeout

from homeassistant.components.recorder.models import StatisticData, StatisticMeanType, StatisticMetaData
from homeassistant.components.recorder.statistics import async_add_external_statistics
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO, UnitOfEnergy, UnitOfTemperature, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import async_get_platforms
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from . import calc, cre
from .const import (
    CATEGORIES,
    CHECK_INTERVAL,
    CONF_AUTO,
    CONF_CATEGORY,
    CONF_DISCOUNT,
    DEFAULT_CATEGORY,
    DOMAIN,
    PRICE_INTERVAL,
    PRICE_RETRY,
)

_LOGGER = logging.getLogger(__name__)

type GazConfigEntry = ConfigEntry[GazCoordinator]


def price_store(hass: HomeAssistant) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.prix")


class GazCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Résumé par compteur (PCE)."""

    config_entry: GazConfigEntry

    def __init__(self, hass: HomeAssistant, entry: GazConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=CHECK_INTERVAL)
        # Gardé sur disque : les totaux ne bougent pas quand les jours les plus anciens sortent de la fenêtre de GRDF.
        self._store: Store[dict[str, calc.Days]] = Store(hass, 1, DOMAIN)
        self._days: dict[str, calc.Days] | None = None
        # Tarifs saisis à la main, prioritaires sur le prix officiel qui commence le même jour.
        self._manual_store: Store[calc.Tariffs] = Store(hass, 1, f"{DOMAIN}.tarifs")
        self._manual: calc.Tariffs = {}
        self._price_store = price_store(hass)
        self._grids: cre.Grids = {}
        self.discount: float = 0.0
        self.category = DEFAULT_CATEGORY
        # Jour où le suivi automatique a été coupé ; vide tant qu'il est actif.
        self._auto_until: str | None = None
        self._price_check: datetime | None = None
        self._price_read: datetime | None = None
        self._price_warned = False
        self.tariffs: calc.Tariffs = {}
        self._chosen_day: date | None = None
        self._warned = False

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        if self._days is None:
            self._days = await self._store.async_load() or {}
            self._manual = await self._manual_store.async_load() or {}
            prices = await self._price_store.async_load() or self._first_settings()
            self._grids = prices.get("grilles", {})
            self.discount = prices.get("remise", 0.0)
            self.category = prices.get("categorie", DEFAULT_CATEGORY)
            self._auto_until = prices.get("jusqu_au")
            self._apply_tariffs()
            for pce, days in self._days.items():
                self._import(pce, days)
        if self.auto and (self._price_check is None or dt_util.utcnow() >= self._price_check):
            self._price_check = dt_util.utcnow() + PRICE_RETRY
            self.config_entry.async_create_background_task(self.hass, self._async_read_prices(), f"{DOMAIN} prix")
        for pce, days in self._read_gazpar().items():
            merged = calc.merge(self._days.get(pce, {}), days)
            if merged != self._days.get(pce):
                self._days[pce] = merged
                await self._store.async_save(self._days)
                self._import(pce, merged)
        return self._summaries()

    def _first_settings(self) -> dict[str, Any]:
        """Réponses données à l'ajout de l'intégration ; ensuite, tout est gardé avec les prix."""
        data = self.config_entry.data
        return {
            "remise": data.get(CONF_DISCOUNT, 0.0),
            "categorie": data.get(CONF_CATEGORY, DEFAULT_CATEGORY),
            "jusqu_au": None if data.get(CONF_AUTO, True) else dt_util.now().date().isoformat(),
        }

    def _summaries(self) -> dict[str, dict[str, Any]]:
        today = dt_util.now().date()
        return {
            pce: calc.summary(calc.priced(days, self.tariffs), today) for pce, days in (self._days or {}).items() if days
        }

    @property
    def auto(self) -> bool:
        return self._auto_until is None

    @property
    def auto_details(self) -> dict[str, Any]:
        today = dt_util.now().date().isoformat()
        coming = min((d for d in self.tariffs if d > today), default=None)
        return {
            "source": f"Prix repère de la CRE ({CATEGORIES[self.category].lower()}), moins la remise",
            "derniere_lecture": self._price_read.isoformat() if self._price_read else None,
            "prochain_prix": self.tariffs[coming]["kwh"] if coming else None,
            "prochain_prix_le": date.fromisoformat(coming).strftime("%d/%m/%Y") if coming else None,
            "saisis_a_la_main": sorted(self._manual),
        }

    @property
    def tariff_day(self) -> date:
        """Début du tarif montré et modifié : le jour choisi, sinon le tarif en vigueur aujourd'hui."""
        if self._chosen_day:
            return self._chosen_day
        today = dt_util.now().date()
        start = max((d for d in self.tariffs if d <= today.isoformat()), default=None)
        return date.fromisoformat(start) if start else today

    @property
    def tariff(self) -> dict[str, float] | None:
        """Tarif en vigueur au jour choisi."""
        return calc.tariff_at(self.tariffs, self.tariff_day.isoformat())

    def select_tariff_day(self, day: date) -> None:
        self._chosen_day = day
        self.async_update_listeners()

    async def async_set_tariff(self, key: str, value: float) -> None:
        """Change à la main le tarif qui commence au jour choisi, ou le crée ; les autres ne bougent pas."""
        self._manual[self.tariff_day.isoformat()] = {"kwh": 0.0, "mois": 0.0, **(self.tariff or {}), key: value}
        await self._manual_store.async_save(self._manual)
        self._tariffs_changed()

    async def async_set_discount(self, value: float) -> None:
        self.discount = value
        await self._async_save_prices()

    async def async_set_auto(self, enabled: bool) -> None:
        if enabled == self.auto:
            return
        self._auto_until = None if enabled else dt_util.now().date().isoformat()
        self._price_check = None
        await self._async_save_prices()
        if enabled:
            await self.async_request_refresh()

    async def async_configure(self, auto: bool, category: str, discount: float) -> None:
        """Page de configuration. Une autre catégorie remplace tous les prix officiels, une fois les nouveaux lus."""
        if category != self.category:
            try:
                grids = await self._async_download(category)
            except (ClientError, TimeoutError, ValueError) as err:
                raise HomeAssistantError("Prix officiels indisponibles pour le moment.") from err
            self.category, self._grids = category, grids
        self.discount = discount
        await self._async_save_prices()
        await self.async_set_auto(auto)

    async def async_reset_prices(self) -> None:
        """Efface les prix saisis à la main, une fois les prix officiels lus."""
        await self._async_read_prices()
        if not self._grids:
            raise HomeAssistantError("Prix officiels indisponibles pour le moment, tes prix sont gardés.")
        self._manual = {}
        self._chosen_day = None
        self._auto_until = None
        await self._manual_store.async_save(self._manual)
        await self._async_save_prices()

    async def _async_download(self, category: str) -> cre.Grids:
        async with async_get_clientsession(self.hass).get(cre.URL, timeout=ClientTimeout(total=60)) as response:
            response.raise_for_status()
            content = await response.read()
        return await self.hass.async_add_executor_job(cre.parse, content, CATEGORIES[category])

    async def _async_read_prices(self) -> None:
        category = self.category
        try:
            grids = await self._async_download(category)
        except (ClientError, TimeoutError, ValueError) as err:
            if not self._price_warned:
                _LOGGER.warning("Prix officiel du gaz illisible, les prix connus sont gardés : %r", err)
                self._price_warned = True
            self._price_check = dt_util.utcnow() + PRICE_RETRY
            return
        if category != self.category:  # changée pendant la lecture
            return
        self._price_warned = False
        self._price_read = dt_util.now()
        self._price_check = dt_util.utcnow() + PRICE_INTERVAL
        merged = {**self._grids, **grids}
        if merged != self._grids:
            self._grids = merged
            await self._async_save_prices()
        else:
            self.async_update_listeners()

    async def _async_save_prices(self) -> None:
        await self._price_store.async_save(
            {
                "grilles": self._grids,
                "remise": self.discount,
                "categorie": self.category,
                "jusqu_au": self._auto_until,
            }
        )
        self._tariffs_changed()

    def _apply_tariffs(self) -> None:
        self.tariffs = {**cre.tariffs(self._grids, self.discount, self._auto_until), **self._manual}

    def _tariffs_changed(self) -> None:
        self._apply_tariffs()
        for pce, days in (self._days or {}).items():
            self._import(pce, days)
        self.async_set_updated_data(self._summaries())

    def _read_gazpar(self) -> dict[str, calc.Days]:
        found = {}
        for platform in async_get_platforms(self.hass, "gazpar"):
            for entity in list(platform.entities.values()):
                try:
                    account = entity._account  # noqa: SLF001
                    days = calc.read(account.dataByFrequency.get("daily") or [])
                    if days:
                        found[account.pceIdentifier] = days
                except (AttributeError, KeyError, TypeError, ValueError) as err:
                    if not self._warned:
                        _LOGGER.warning("Données de l'intégration Gazpar illisibles, a-t-elle changé ? %r", err)
                        self._warned = True
        return found

    def _import(self, pce: str, days: calc.Days) -> None:
        days = calc.priced(days, self.tariffs)
        suffix = "".join(c for c in pce.lower() if c.isalnum())
        for kind, name, key, unit, unit_class in (
            ("consommation", "Gaz consommation", "kwh", UnitOfEnergy.KILO_WATT_HOUR, "energy"),
            ("volume", "Gaz volume", "m3", UnitOfVolume.CUBIC_METERS, "volume"),
            ("cout", "Gaz coût TTC", "eur", CURRENCY_EURO, None),
            ("temperature", "Gaz température extérieure (GRDF)", "t", UnitOfTemperature.CELSIUS, "temperature"),
        ):
            is_mean = key == "t"
            data = [
                StatisticData(start=_midnight(day), mean=value, min=value, max=value)
                if is_mean
                else StatisticData(start=_midnight(day), state=value, sum=total)
                for day, value, total in calc.rows(days, key)
            ]
            if data:
                async_add_external_statistics(
                    self.hass,
                    StatisticMetaData(
                        source=DOMAIN,
                        statistic_id=f"{DOMAIN}:{kind}_{suffix}",
                        name=name,
                        unit_of_measurement=unit,
                        unit_class=unit_class,
                        has_sum=not is_mean,
                        mean_type=StatisticMeanType.ARITHMETIC if is_mean else StatisticMeanType.NONE,
                    ),
                    data,
                )


def _midnight(d: date) -> datetime:
    return datetime.combine(d, time(), tzinfo=dt_util.get_default_time_zone())
