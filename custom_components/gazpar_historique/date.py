"""Premier jour du tarif montré par les champs de prix."""
from __future__ import annotations

from datetime import date
from typing import Any

from homeassistant.components.date import DateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GazConfigEntry
from .entity import TariffEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: GazConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([TariffStart(entry.runtime_data, "debut")])


class TariffStart(TariffEntity, DateEntity):
    _attr_name = "Valable à partir du"
    _attr_icon = "mdi:calendar-start"

    @property
    def native_value(self) -> date | None:
        return self.coordinator.tariff_day

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"tarifs": [{"debut": d, **t} for d, t in sorted(self.coordinator.tariffs.items(), reverse=True)]}

    async def async_set_value(self, value: date) -> None:
        self.coordinator.select_tariff_day(value)
