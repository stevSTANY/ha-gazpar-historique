"""python tests/run_cre.py OPEN_DATA_GRDF.xlsx (fichier de https://www.cre.fr, rubrique open data)."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "custom_components" / "gazpar_historique"))
import cre

content = pathlib.Path(sys.argv[1]).read_bytes()
g, h = cre.parse(content, "Cuisson/eau chaude"), cre.parse(content, "Chauffage")
assert g["2026-12-01"]["kwh"] == 0.20155 and round(g["2026-12-01"]["an"], 2) == 152.46, g
assert h["2026-12-01"]["kwh"] == 0.16896 and round(h["2026-12-01"]["an"], 2) == 360.79, h
assert g["2027-01-01"]["kwh"] == 0.20961 and h["2027-01-01"]["kwh"] == 0.17708
assert "2024-01-01" in g and all(d.endswith("-01") for d in g) and set(g) == set(h)
t = cre.tariffs(g, .01)
assert t["2026-12-01"] == {"kwh": 0.18955, "mois": 12.7}, t["2026-12-01"]
assert max(cre.tariffs(g, 0, "2026-12-28")) == "2026-12-01"
for bad, category in ((b"", "Chauffage"), (b"PK", "Chauffage"), (content[:5000], "Chauffage"), (content, "Inconnue")):
    try:
        cre.parse(bad, category)
    except ValueError:
        continue
    raise AssertionError("fichier abîmé accepté")
print("OK", len(g), "mois")
