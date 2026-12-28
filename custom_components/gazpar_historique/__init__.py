"""Historique complet du gaz à partir de l'intégration Gazpar.

Aucune requête vers GRDF (seul le prix officiel du gaz est lu, sur cre.fr) : l'intégration Gazpar garde en mémoire
tous les jours téléchargés (3 ans par défaut), mais n'en montre que 14 dans son capteur.
"""
from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import GazConfigEntry, GazCoordinator, price_store

PLATFORMS = [Platform.BUTTON, Platform.DATE, Platform.NUMBER, Platform.SENSOR, Platform.SWITCH]


async def async_setup_entry(hass: HomeAssistant, entry: GazConfigEntry) -> bool:
    coordinator = GazCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GazConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: GazConfigEntry) -> None:
    """Oublie les réglages de prix ; l'historique des relevés est gardé, GRDF ne le redonnerait pas en entier."""
    await price_store(hass).async_remove()
