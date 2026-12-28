"""Efface les prix saisis à la main."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import GazConfigEntry
from .entity import TariffEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: GazConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([OfficialPrices(entry.runtime_data, "officiel")])


class OfficialPrices(TariffEntity, ButtonEntity):
    _attr_name = "Remettre les prix officiels"
    _attr_icon = "mdi:restore"

    async def async_press(self) -> None:
        await self.coordinator.async_reset_prices()
