"""Réglages du prix du gaz, à l'ajout puis avec le bouton « Configurer ».

Les identifiants GRDF ne sont pas demandés ici : ils sont dans l'intégration Gazpar.
"""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import CATEGORIES, CONF_AUTO, CONF_CATEGORY, CONF_DISCOUNT, DEFAULT_CATEGORY, DOMAIN


def _schema(auto: bool, category: str, discount: float) -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_AUTO, default=auto): BooleanSelector(),
        vol.Required(CONF_CATEGORY, default=category): SelectSelector(SelectSelectorConfig(
            options=list(CATEGORIES), translation_key=CONF_CATEGORY, mode=SelectSelectorMode.LIST
        )),
        vol.Required(CONF_DISCOUNT, default=discount): NumberSelector(NumberSelectorConfig(
            min=0, max=0.1, step="any", unit_of_measurement="€/kWh", mode=NumberSelectorMode.BOX
        )),
    })


class GazparHistoriqueConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return GazparHistoriqueOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self.hass.config_entries.async_entries("gazpar"):
            return self.async_abort(reason="gazpar_missing")
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=_schema(True, DEFAULT_CATEGORY, 0.0))
        return self.async_create_entry(title="Gazpar historique", data=user_input)


class GazparHistoriqueOptionsFlow(OptionsFlow):
    """Les réglages vivent avec les prix : les champs du tableau de bord changent les mêmes valeurs."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if coordinator is None:
            return self.async_abort(reason="not_loaded")
        errors = {}
        if user_input is not None:
            try:
                await coordinator.async_configure(
                    user_input[CONF_AUTO], user_input[CONF_CATEGORY], user_input[CONF_DISCOUNT]
                )
            except HomeAssistantError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_create_entry(data={})
        schema = _schema(coordinator.auto, coordinator.category, coordinator.discount)
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(schema, user_input), errors=errors
        )
