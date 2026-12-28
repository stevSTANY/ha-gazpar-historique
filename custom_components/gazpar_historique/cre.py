"""Prix repère de vente de gaz publié chaque mois par la CRE, le régulateur. Sans dépendance à Home Assistant.

Beaucoup d'offres « indexées » suivent ce prix (prix moyen de la catégorie du client), moins une remise par kWh.
"""
from __future__ import annotations

from datetime import date, timedelta
import io
import re
from xml.etree import ElementTree
import zipfile

URL = "https://www.cre.fr/fileadmin/Documents/Open_data/Marches_de_detail/OPEN_DATA_GRDF.xlsx"
VAT = 1.2
MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
          "décembre")
MAX_SIZE = 20_000_000

# {premier jour du mois ISO: {"kwh": € TTC par kWh, "an": € TTC d'abonnement par an}}
type Grids = dict[str, dict[str, float]]


def parse(content: bytes, category: str) -> Grids:
    """Lit, pour une catégorie de client (« Cuisson/eau chaude » ou « Chauffage »), l'onglet d'historique et la grille du mois à venir. Lève ValueError si le fichier a changé de forme."""
    out: Grids = {}
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as book:
            if sum(info.file_size for info in book.infolist()) > MAX_SIZE:
                raise ValueError("fichier trop gros")
            texts = ["".join(t.text or "" for t in item.iter() if _tag(t) == "t")
                     for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
            for name in book.namelist():
                if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name):
                    rows = _rows(book.read(name), texts)
                    out = {**_coming(rows, category), **out, **_history(rows, category)}
    except (zipfile.BadZipFile, KeyError, IndexError, ElementTree.ParseError) as err:
        raise ValueError(f"fichier illisible : {err!r}") from err
    out = {day: grid for day, grid in out.items() if 0.02 < grid["kwh"] < 1 and 20 < grid["an"] < 1000}
    if not out:
        raise ValueError("aucune grille trouvée")
    return out


def _tag(node: ElementTree.Element) -> str:
    return node.tag.rpartition("}")[2]


def _rows(xml: bytes, texts: list[str]) -> list[dict[str, str | float]]:
    rows = []
    for row in (n for n in ElementTree.fromstring(xml).iter() if _tag(n) == "row"):
        cells: dict[str, str | float] = {}
        for cell in row:
            value = next((n.text for n in cell if _tag(n) == "v"), None)
            column = re.match(r"[A-Z]+", cell.get("r", ""))
            if value is None or column is None:
                continue
            if cell.get("t") == "s":
                cells[column[0]] = " ".join(texts[int(value)].split())
            elif cell.get("t") in (None, "n"):
                cells[column[0]] = float(value)
        if cells:
            rows.append(cells)
    return rows


def _history(rows: list[dict[str, str | float]], category: str) -> Grids:
    """Un bloc par mois ; chaque catégorie y a deux colonnes, HT puis TTC, la première sous le nom de la catégorie."""
    out: Grids = {}
    for i, row in enumerate(rows):
        serial = row.get("A")
        first = next((c for c in "BD" if row.get(c) == category), None)
        if not isinstance(serial, float) or first is None or i + 1 >= len(rows):
            continue
        ttc = chr(ord(first) + 1)
        if rows[i + 1].get(ttc) != "TTC":
            continue
        day = (date(1899, 12, 30) + timedelta(days=int(serial))).isoformat()
        block = {str(r.get("A")).split(" (")[0]: r.get(ttc) for r in rows[i + 2:i + 4]}
        year, kwh = block.get("Abonnement"), block.get("Part variable moyenne")
        if isinstance(year, float) and isinstance(kwh, float):
            out[day] = {"kwh": kwh, "an": year}
    return out


def _coming(rows: list[dict[str, str | float]], category: str) -> Grids:
    title = next((re.match(r"Grilles? tarifaires? TTC .* 1er (\S+) (\d{4})", str(r.get("B", ""))) for r in rows[:1]), None)
    if title is None or title[1].lower() not in MONTHS:
        return {}
    day = date(int(title[2]), MONTHS.index(title[1].lower()) + 1, 1).isoformat()
    for row in rows:
        year, mwh = row.get("C"), row.get("E")
        if row.get("B") == category and isinstance(year, float) and isinstance(mwh, float):
            return {day: {"kwh": round(mwh / 1000, 5), "an": year}}
    return {}


def tariffs(grids: Grids, discount: float, until: str | None = None) -> dict[str, dict[str, float]]:
    """Tarifs par premier jour, remise HT par kWh déduite. Avec « until », les mois suivants ne sont pas suivis."""
    return {
        day: {"kwh": round(grid["kwh"] - discount * VAT, 5), "mois": round(grid["an"] / 12, 2)}
        for day, grid in grids.items()
        if until is None or day <= until
    }
