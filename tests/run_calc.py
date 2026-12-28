import sys, pathlib
from datetime import date, timedelta
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "custom_components" / "gazpar_historique"))
import calc

d = calc.read([{"start_date": "2026-12-26", "energy_kwh": 1.45, "volume_m3": .13, "temperature_degC": 8.18},
    {"start_date": "2026-12-25", "energy_kwh": 0}, {"start_date": "2026-12-24", "energy_kwh": None},
    {"start_date": "2026-12-23T00:00:00", "energy_kwh": 1.56}])
assert len(d) == 4 and "kwh" not in d["2026-12-24"], d
assert calc.rows(d, "kwh")[-1][2] == 3.01 and len(calc.rows(d, "t")) == 1
assert calc.summary({}, date(2026, 1, 1)) == {}
s = calc.summary(d, date(2026, 12, 28))  # historique trop court : aucune comparaison inventée
assert s["year_versus"] is None and s["forecast"] is None and s["rolling"] is None and s["month"] == 3.01 and s["month_m3"] == .13 and s["rolling_m3"] is None, s

# 1 kWh par jour en 2025, 2 kWh par jour en 2026 jusqu'au 26/12
full, day = {}, date(2024, 12, 1)
while day <= date(2026, 12, 26):
    full[day.isoformat()] = {"kwh": 2.0 if day.year == 2026 else 1.0}
    day += timedelta(days=1)
s = calc.summary(full, date(2026, 12, 28))
assert s["year"] == 720 and s["year_versus"] == 100.0 and s["month_versus"] == 100.0 and s["month_before"] == 26, s
assert s["forecast"] == 725 and s["rolling"] == 725 and s["month_average"] == 2 and s["week"] == 14, s
assert s["record_day"] == date(2026, 12, 26)
s = calc.summary(full, date(2027, 1, 1))  # 1er janvier, relevé en retard
assert s["year"] == 0 and s["month"] == 0 and s["year_versus"] is None and s["forecast"] is None and s["month_average"] is None, s
full["2028-02-29"] = {"kwh": 1.0}
calc.summary(full, date(2028, 2, 29))

g = calc.read([
    {"start_date": "2026-11-30", "energy_kwh": 22, "volume_m3": 2, "start_index_m3": 100, "end_index_m3": 102,
     "converter_factor_kwh/m3": 11, "type": "Mesuré"},
    {"start_date": "2026-12-01", "energy_kwh": 11, "volume_m3": 1, "start_index_m3": 102, "end_index_m3": 103,
     "converter_factor_kwh/m3": 11, "type": "Calculé"},
    {"start_date": "2026-12-02", "energy_kwh": None, "type": "Absence de Données"}])
s = calc.summary(g, date(2026, 12, 3))
assert s["table"][0]["qualification"] == "Absence de Données" and s["table"][0]["energie_kwh"] is None
assert s["last_day"] == date(2026, 12, 1) and s["index_end"] == 103 and s["nature"] == "Calculé" and s["coefficient"] == 11
assert [m["periode"] for m in s["months"]] == ["2026-12", "2026-11"] and s["years"][0]["energie_kwh"] == 33
assert s["years"][0]["index_debut"] == 100 and s["years"][0]["index_fin"] == 103 and s["years"][0]["coefficient"] == 11
kept = calc.merge(g, {"2026-11-30": {"q": "Absence de Données"}, "2026-12-02": {"kwh": 5.0}})
assert kept["2026-11-30"]["kwh"] == 22 and kept["2026-12-02"]["kwh"] == 5
T = {"2025-06-01": {"kwh": .10, "mois": 0.0}, "2026-01-01": {"kwh": .20, "mois": 365 / 12}}
p = calc.priced({"2024-01-01": {"kwh": 10.0}, "2025-12-31": {"kwh": 10.0}, "2026-01-01": {"kwh": 10.0}, "2026-01-02": {"q": "Absence de Données"}}, T)
assert [round(p[d].get("eur", -1), 6) for d in sorted(p)] == [1.0, 1.0, 3.0, -1], p
s = calc.summary(p, date(2026, 1, 3))
assert s["year_eur"] == 3.0 and s["last_eur"] == 3.0 and s["years"][0]["cout"] == 3.0 and s["table"][0]["cout"] is None
assert "last_eur" not in calc.summary(g, date(2026, 12, 3)) and calc.priced(g, {}) is g and calc.tariff_at({}, "2026-01-01") is None
print("OK")
