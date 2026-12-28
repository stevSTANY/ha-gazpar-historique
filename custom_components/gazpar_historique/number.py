"""Prix du gaz : suivi automatiquement ou saisi à la main."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import CURRENCY_EURO
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GazConfigEntry, GazCoordinator
from .entity import TariffEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: GazConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([
        TariffNumber(entry.runtime_data, "kwh", "Prix du kWh TTC", f"{CURRENCY_EURO}/kWh", 1, 0.0001, "mdi:currency-eur"),
        TariffNumber(
            entry.runtime_data, "mois", "Abonnement par mois TTC", CURRENCY_EURO, 200, 0.01, "mdi:calendar-month"
        ),
        DiscountNumber(
            entry.runtime_data, "remise", "Remise HT par kWh", f"{CURRENCY_EURO}/kWh", 0.1, 0.0001, "mdi:sale"
        ),
    ])


class TariffNumber(TariffEntity, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0

    def __init__(
        self, coordinator: GazCoordinator, key: str, name: str, unit: str, maximum: float, step: float, icon: str
    ) -> None:
        super().__init__(coordinator, key)
        self._key = key
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit
        self._attr_native_max_value = maximum
        self._attr_native_step = step
        self._attr_icon = icon

    @property
    def native_value(self) -> float | None:
        tariff = self.coordinator.tariff
        return tariff[self._key] if tariff else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_tariff(self._key, value)


class DiscountNumber(TariffNumber):
    @property
    def native_value(self) -> float:
        return self.coordinator.discount

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_discount(value)
