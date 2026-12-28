"""Page de configuration et prix dans un vrai Home Assistant, avec des données inventées."""
from datetime import datetime
from unittest.mock import patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.gazpar_historique import coordinator as module, cre
from custom_components.gazpar_historique.const import DOMAIN

PRICES = {"Cuisson/eau chaude": {"2026-01-01": {"kwh": 0.2, "an": 120.0}}, "Chauffage": {"2026-01-01": {"kwh": 0.1, "an": 360.0}}}
DAYS = {"00000000000000": {"2026-12-26": {"kwh": 10.0, "m3": 1.0}}}
NUMBERS = ("number.tarif_du_gaz_prix_du_kwh_ttc", "number.tarif_du_gaz_abonnement_par_mois_ttc", "number.tarif_du_gaz_remise_ht_par_kwh")


@pytest.fixture(autouse=True)
def world(hass, aioclient_mock, freezer):
    freezer.move_to("2026-12-28 12:00:00+00:00")
    aioclient_mock.get(cre.URL, content=b"x")
    with (
        patch.object(cre, "parse", side_effect=lambda content, category: dict(PRICES[category])) as parse,
        patch.object(module.GazCoordinator, "_read_gazpar", return_value=DAYS),
        patch.object(module, "async_add_external_statistics"),
    ):
        yield parse


def values(hass):
    return [float(hass.states.get(e).state) for e in NUMBERS]


async def add(hass, **answers):
    MockConfigEntry(domain="gazpar").add_to_hass(hass)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["step_id"] == "user"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"auto": True, "category": "cooking", "discount": 0, **answers})
    await hass.async_block_till_done(wait_background_tasks=True)
    assert r["type"] is FlowResultType.CREATE_ENTRY
    return r["result"]


async def options(hass, entry, **answers):
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["step_id"] == "init"
    shown = {str(k): k.default() for k in r["data_schema"].schema}
    r = await hass.config_entries.options.async_configure(r["flow_id"], {**shown, **answers})
    await hass.async_block_till_done(wait_background_tasks=True)
    return shown, r


async def test_needs_gazpar(hass):
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert r["type"] is FlowResultType.ABORT and r["reason"] == "gazpar_missing"


async def test_add_then_configure(hass, world):
    entry = await add(hass, category="heating", discount=0.01)
    assert values(hass) == [0.088, 30.0, 0.01]
    shown, r = await options(hass, entry, category="cooking", discount=0)
    assert shown == {"auto": True, "category": "heating", "discount": 0.01} and r["type"] is FlowResultType.CREATE_ENTRY
    assert values(hass) == [0.2, 10.0, 0.0]
    # Les champs du tableau de bord et la page de configuration changent la même remise.
    await hass.services.async_call("number", "set_value", {"entity_id": NUMBERS[2], "value": 0.005}, blocking=True)
    shown, _ = await options(hass, entry, auto=False)
    assert shown["discount"] == 0.005 and hass.states.get("switch.tarif_du_gaz_prix_automatique").state == "off"
    # Prix officiels illisibles : rien n'est perdu.
    world.side_effect = ValueError
    _, r = await options(hass, entry, category="heating")
    assert r["errors"] == {"base": "cannot_connect"} and values(hass)[0] == 0.194
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert values(hass) == [0.194, 10.0, 0.005]


async def test_manual_from_start(hass):
    await add(hass, auto=False)
    assert hass.states.get("switch.tarif_du_gaz_prix_automatique").state == "off"
    assert hass.states.get(NUMBERS[0]).state == "unknown"


async def test_upgrade_keeps_prices(hass, hass_storage):
    """Installation d'avant la page de configuration : aucune réponse, mais des prix gardés."""
    hass_storage["gazpar_historique.prix"] = {"version": 1, "minor_version": 1, "key": "gazpar_historique.prix",
        "data": {"grilles": PRICES["Cuisson/eau chaude"], "remise": 0.01, "jusqu_au": None}}
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert values(hass) == [0.188, 10.0, 0.01]
    assert (await options(hass, entry))[0] == {"auto": True, "category": "cooking", "discount": 0.01}
