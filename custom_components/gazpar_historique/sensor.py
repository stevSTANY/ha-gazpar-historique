"""Capteurs calculés sur tout l'historique du gaz."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorEntityDescription
from homeassistant.const import CURRENCY_EURO, PERCENTAGE, UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GazConfigEntry, GazCoordinator


@dataclass(frozen=True, kw_only=True)
class GazDescription(SensorEntityDescription):
    attributes: Callable[[dict[str, Any]], dict[str, Any]] | None = None


def _kwh(key: str, name: str, icon: str, digits: int = 1, attributes=None) -> GazDescription:
    return GazDescription(
        key=key, name=name, icon=icon, device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR, suggested_display_precision=digits,
        attributes=attributes,
    )


def _m3(key: str, name: str, icon: str, digits: int = 1, attributes=None) -> GazDescription:
    return GazDescription(
        key=key, name=name, icon=icon, device_class=SensorDeviceClass.GAS,
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS, suggested_display_precision=digits,
        attributes=attributes,
    )


def _eur(key: str, name: str, icon: str, attributes=None) -> GazDescription:
    return GazDescription(
        key=key, name=name, icon=icon, device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement=CURRENCY_EURO, suggested_display_precision=2, attributes=attributes,
    )


def _percent(key: str, name: str, attributes) -> GazDescription:
    return GazDescription(
        key=key, name=name, icon="mdi:swap-vertical", native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0, attributes=attributes,
    )


def _record(d: dict[str, Any]) -> dict[str, Any]:
    return {"jour": d["record_day"].isoformat(), "le": d["record_day"].strftime("%d/%m/%Y")}


SENSORS = (
    _kwh("last", "Dernier jour", "mdi:fire", 2,
         lambda d: {"jour": d["last_day"].isoformat(), "volume_m3": d["last_m3"], "temperature": d["last_t"]}),
    GazDescription(key="last_day", name="Date du dernier relevé", icon="mdi:calendar-check",
                   device_class=SensorDeviceClass.DATE,
                   attributes=lambda d: {"premier_jour": d["first_day"].isoformat(), "jours_connus": d["count"]}),
    _kwh("week", "7 jours", "mdi:calendar-week"),
    _kwh("month30", "30 jours", "mdi:calendar-range"),
    _kwh("month", "Mois en cours", "mdi:calendar-month"),
    _percent("month_versus", "Mois comparé à l'an dernier", lambda d: {"an_dernier_kwh": d["month_before"]}),
    _kwh("month_average", "Moyenne par jour du mois", "mdi:chart-bell-curve", 2),
    _kwh("year", "Année en cours", "mdi:sigma", 0),
    _percent("year_versus", "Année comparée à l'an dernier", lambda d: {"an_dernier_kwh": d["year_before"]}),
    _kwh("rolling", "12 derniers mois", "mdi:calendar-sync", 0),
    _kwh("forecast", "Prévision de l'année", "mdi:crystal-ball", 0),
    _kwh("record", "Jour record", "mdi:trophy", 1, _record),
    _m3("index_start", "Index de début", "mdi:counter", 0),
    _m3("index_end", "Index de fin", "mdi:counter", 0),
    GazDescription(key="coefficient", name="Coefficient de conversion", icon="mdi:swap-horizontal",
                   native_unit_of_measurement="kWh/m³", suggested_display_precision=2),
    GazDescription(key="nature", name="Nature du relevé", icon="mdi:information-outline"),
    GazDescription(key="quality", name="Qualification du relevé", icon="mdi:check-decagram"),
    GazDescription(key="count", name="Relevés", icon="mdi:table", native_unit_of_measurement="jours",
                   attributes=lambda d: {"releves": d["table"], "mois": d["months"], "annees": d["years"]}),
    _m3("last_m3", "Dernier jour en m3", "mdi:fire", 2),
    _m3("week_m3", "7 jours en m3", "mdi:calendar-week", 2),
    _m3("month30_m3", "30 jours en m3", "mdi:calendar-range"),
    _m3("month_m3", "Mois en cours en m3", "mdi:calendar-month", 2),
    _m3("year_m3", "Année en cours en m3", "mdi:sigma"),
    _m3("rolling_m3", "12 derniers mois en m3", "mdi:calendar-sync"),
    _m3("record_m3", "Jour record en m3", "mdi:trophy", 1, _record),
    _eur("last_eur", "Coût du dernier jour", "mdi:fire"),
    _eur("week_eur", "Coût sur 7 jours", "mdi:calendar-week"),
    _eur("month30_eur", "Coût sur 30 jours", "mdi:calendar-range"),
    _eur("month_eur", "Coût du mois en cours", "mdi:calendar-month"),
    _eur("year_eur", "Coût de l'année en cours", "mdi:sigma"),
    _eur("rolling_eur", "Coût sur 12 mois", "mdi:calendar-sync"),
    _eur("forecast_eur", "Coût prévu de l'année", "mdi:crystal-ball"),
    _eur("record_eur", "Coût du jour record", "mdi:trophy", _record),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: GazConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def add_new() -> None:
        # Au démarrage, Gazpar n'a pas toujours fini son premier téléchargement.
        for pce in set(coordinator.data) - known:
            known.add(pce)
            async_add_entities(GazSensor(coordinator, pce, description) for description in SENSORS)

    entry.async_on_unload(coordinator.async_add_listener(add_new))
    add_new()


class GazSensor(CoordinatorEntity[GazCoordinator], SensorEntity):
    _attr_has_entity_name = True
    # Déjà dans les statistiques : inutile de les recopier dans l'historique à chaque changement.
    _unrecorded_attributes = frozenset({"releves", "mois", "annees"})
    entity_description: GazDescription

    def __init__(self, coordinator: GazCoordinator, pce: str, description: GazDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._pce = pce
        self._attr_unique_id = f"{pce}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, pce)}, name="Gaz", manufacturer="GRDF", entry_type=DeviceEntryType.SERVICE
        )

    @property
    def _summary(self) -> dict[str, Any]:
        return self.coordinator.data.get(self._pce, {})

    @property
    def native_value(self) -> Any:
        return self._summary.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if not self._summary or self.entity_description.attributes is None:
            return None
        return self.entity_description.attributes(self._summary)
