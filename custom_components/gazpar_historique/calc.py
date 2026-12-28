"""Calculs sans dépendance à Home Assistant, pour pouvoir les tester à part.

Un historique est un dictionnaire {jour ISO: valeurs}. Clés possibles : kwh, m3, t (température), i0 et i1 (index de
début et de fin), c (coefficient) et q (qualification). Un jour sans mesure n'a pas de "kwh".
"""
from __future__ import annotations

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

type Days = dict[str, dict[str, Any]]
# {premier jour ISO: {"kwh": € par kWh, "mois": € fixes par mois}}
type Tariffs = dict[str, dict[str, float]]

FIELDS = {
    "kwh": "energy_kwh",
    "m3": "volume_m3",
    "t": "temperature_degC",
    "i0": "start_index_m3",
    "i1": "end_index_m3",
    "c": "converter_factor_kwh/m3",
}
CALCULATED = "Calculé"


def read(readings: Iterable[dict[str, Any]]) -> Days:
    out: Days = {}
    for reading in readings:
        values: dict[str, Any] = {
            key: float(reading[source]) for key, source in FIELDS.items() if reading.get(source) is not None
        }
        if values.get("kwh", 0) < 0:
            continue
        if reading.get("type"):
            values["q"] = str(reading["type"])
        out[date.fromisoformat(str(reading["start_date"])[:10]).isoformat()] = values
    return out


def merge(old: Days, new: Days) -> Days:
    """Les nouvelles valeurs gagnent, mais une mesure connue n'est jamais effacée par une absence de données."""
    return {**old, **{d: v for d, v in new.items() if "kwh" in v or "kwh" not in old.get(d, {})}}


def nature(values: dict[str, Any]) -> str | None:
    """Gazpar ne transmet pas ce champ, mais ne lit chez GRDF que les relevés de nature « Informative Journalier »."""
    if "q" not in values:
        return None
    return CALCULATED if values["q"] == CALCULATED else "Informative Journalier"


def table(days: Days, count: int) -> list[dict[str, Any]]:
    """Les derniers jours, du plus récent au plus ancien, jours sans mesure compris."""
    return [
        {
            "jour": d,
            "index_debut": days[d].get("i0"),
            "index_fin": days[d].get("i1"),
            "volume_m3": days[d].get("m3"),
            "coefficient": days[d].get("c"),
            "energie_kwh": days[d].get("kwh"),
            "cout": round(days[d]["eur"], 2) if "eur" in days[d] else None,
            "temperature": days[d].get("t"),
            "nature": nature(days[d]),
            "qualification": days[d].get("q"),
        }
        for d in sorted(days, reverse=True)[:count]
    ]


def periods(days: Days, length: int) -> list[dict[str, Any]]:
    """Totaux par mois (length=7) ou par année (length=4), du plus récent au plus ancien."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for d in sorted(days):
        if "kwh" in days[d]:
            groups.setdefault(d[:length], []).append(days[d])
    out = []
    for key in sorted(groups, reverse=True):
        group = groups[key]
        kwh, m3 = sum(v["kwh"] for v in group), sum(v.get("m3", 0) for v in group)
        indexes = [v for v in group if "i0" in v and "i1" in v]
        temperatures = [v["t"] for v in group if "t" in v]
        out.append({
            "periode": key,
            "index_debut": indexes[0]["i0"] if indexes else None,
            "index_fin": indexes[-1]["i1"] if indexes else None,
            "volume_m3": round(m3, 2),
            "coefficient": round(kwh / m3, 2) if m3 else None,
            "energie_kwh": round(kwh, 1),
            "cout": round(sum(v["eur"] for v in group), 2) if all("eur" in v for v in group) else None,
            "temperature": round(sum(temperatures) / len(temperatures), 1) if temperatures else None,
            "jours": len(group),
        })
    return out


def tariff_at(tariffs: Tariffs, day: str) -> dict[str, float] | None:
    """Tarif en vigueur ce jour-là. Avant le premier tarif connu, c'est lui qui sert."""
    if not tariffs:
        return None
    return tariffs[max((start for start in tariffs if start <= day), default=min(tariffs))]


def priced(days: Days, tariffs: Tariffs) -> Days:
    """Ajoute "eur" à chaque jour mesuré : kWh × prix + part fixe du jour."""
    if not tariffs:
        return days
    out = {}
    for d, values in days.items():
        if "kwh" in values:
            tariff = tariff_at(tariffs, d)
            values = {**values, "eur": values["kwh"] * tariff["kwh"] + tariff["mois"] * 12 / 365}
        out[d] = values
    return out


def rows(days: Days, key: str) -> list[tuple[date, float, float]]:
    """(jour, valeur du jour, total depuis le premier jour connu)."""
    total = 0.0
    out = []
    for day in sorted(days):
        if key in days[day]:
            total += days[day][key]
            out.append((date.fromisoformat(day), round(days[day][key], 4), round(total, 4)))
    return out


def total(days: Days, first: date, last: date, key: str = "kwh") -> float:
    return sum(v.get(key, 0) for d, v in days.items() if first.isoformat() <= d <= last.isoformat())


def year_before(day: date) -> date:
    return day.replace(year=day.year - 1, day=28) if (day.month, day.day) == (2, 29) else day.replace(year=day.year - 1)


def _versus(days: Days, first: date, last: date) -> tuple[float | None, float | None]:
    """(écart en %, consommation l'an dernier) sur la même période, ou rien si l'an dernier n'est pas connu."""
    before_first, before_last = year_before(first), year_before(last)
    if last < first or min(days) > before_first.isoformat():
        return None, None
    before = total(days, before_first, before_last)
    if not before:
        return None, None
    return round((total(days, first, last) / before - 1) * 100, 1), round(before, 1)


def summary(days: Days, today: date) -> dict[str, Any]:
    """Tout ce que montrent les capteurs. Les comparaisons s'arrêtent au dernier jour relevé, pas à aujourd'hui."""
    everything = days
    days = {d: v for d, v in days.items() if "kwh" in v}
    if not days:
        return {}
    last_iso = max(days)
    last = date.fromisoformat(last_iso)
    month, year = today.replace(day=1), today.replace(month=1, day=1)
    month_versus, month_before = _versus(days, month, last)
    year_versus, year_before_kwh = _versus(days, year, last)
    year_kwh = total(days, year, last)
    # Prévision : déjà consommé cette année + ce qui avait été consommé l'an dernier sur les jours restants.
    forecast = None
    if last >= year and year_before_kwh is not None:
        forecast = year_kwh + total(days, year_before(last) + timedelta(days=1), date(year.year - 1, 12, 31))
    record = max(sorted(days, reverse=True), key=lambda d: days[d]["kwh"])
    month_days = [d for d in days if d >= month.isoformat()]
    # La moyenne d'une année entière demande un an d'historique.
    rolling_first = last - timedelta(days=364)
    rolling = total(days, rolling_first, last) if min(days) <= rolling_first.isoformat() else None
    costs = {}
    if "eur" in days[last_iso]:
        costs = {
            "last_eur": round(days[last_iso]["eur"], 2),
            "week_eur": round(total(days, last - timedelta(days=6), last, "eur"), 2),
            "month30_eur": round(total(days, last - timedelta(days=29), last, "eur"), 2),
            "month_eur": round(total(days, month, last, "eur"), 2),
            "year_eur": round(total(days, year, last, "eur"), 2),
            "rolling_eur": round(total(days, rolling_first, last, "eur"), 2) if rolling is not None else None,
            "record_eur": round(days[record]["eur"], 2),
            "forecast_eur": round(
                total(days, year, last, "eur")
                + total(days, year_before(last) + timedelta(days=1), date(year.year - 1, 12, 31), "eur"), 2
            ) if forecast is not None else None,
        }
    return costs | {
        "last": days[last_iso]["kwh"],
        "last_day": last,
        "last_m3": days[last_iso].get("m3"),
        "last_t": days[last_iso].get("t"),
        "week": round(total(days, last - timedelta(days=6), last), 2),
        "month30": round(total(days, last - timedelta(days=29), last), 2),
        "month": round(total(days, month, last), 2),
        "month_versus": month_versus,
        "month_before": month_before,
        "month_average": round(total(days, month, last) / len(month_days), 2) if month_days else None,
        "year": round(year_kwh, 1),
        "year_versus": year_versus,
        "year_before": year_before_kwh,
        "rolling": round(rolling, 1) if rolling is not None else None,
        "forecast": round(forecast) if forecast is not None else None,
        "record": days[record]["kwh"],
        "record_day": date.fromisoformat(record),
        "week_m3": round(total(days, last - timedelta(days=6), last, "m3"), 2),
        "month30_m3": round(total(days, last - timedelta(days=29), last, "m3"), 2),
        "month_m3": round(total(days, month, last, "m3"), 2),
        "year_m3": round(total(days, year, last, "m3"), 1),
        "rolling_m3": round(total(days, rolling_first, last, "m3"), 1) if rolling is not None else None,
        "record_m3": days[record].get("m3"),
        "first_day": date.fromisoformat(min(days)),
        "count": len(days),
        "index_start": days[last_iso].get("i0"),
        "index_end": days[last_iso].get("i1"),
        "coefficient": days[last_iso].get("c"),
        "nature": nature(days[last_iso]),
        "quality": days[last_iso].get("q"),
        "table": table(everything, 31),
        "months": periods(days, 7)[:36],
        "years": periods(days, 4),
    }
