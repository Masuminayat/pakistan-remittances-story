"""Build and verify `data/raw/MANIFEST.csv`.

The manifest records, for every raw file: relative path, source URL (taken from `sources.txt`),
download date, size, sha256 and a row count (data rows; for Excel files the sum over sheets
of non-empty rows). Raw files are never modified; this module only reads them.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

from .paths import RAW, left_out

# Source URL and download date per raw file, transcribed from data/raw/sources.txt (+ sources_added.txt).
# (The test suite checks that every URL below literally appears in sources.txt.)
SOURCES = {
    "wb_pakistan_all_indicators/API_PAK_DS2_en_csv_v2_259999.csv":
        ("https://api.worldbank.org/v2/en/country/PAK?downloadformat=csv", "2026-12-08"),
    "wb_pakistan_all_indicators/Metadata_Country_API_PAK_DS2_en_csv_v2_259999.csv":
        ("https://api.worldbank.org/v2/en/country/PAK?downloadformat=csv", "2026-12-08"),
    "wb_pakistan_all_indicators/Metadata_Indicator_API_PAK_DS2_en_csv_v2_259999.csv":
        ("https://api.worldbank.org/v2/en/country/PAK?downloadformat=csv", "2026-12-08"),
    "wb_peers_core_indicators.csv":
        ("https://api.worldbank.org/v2/country/PAK;IND;BGD;LKA;NPL;EGY;SAS/indicator/<code>?format=json&date=2000:2025&per_page=20000",
         "2026-12-08"),
    "owid_inflation.csv":
        ("https://ourworldindata.org/grapher/inflation-of-consumer-prices.csv?v=1&csvType=full", "2026-12-08"),
    "owid_gdp_per_capita_ppp.csv":
        ("https://ourworldindata.org/grapher/gdp-per-capita-worldbank.csv?v=1&csvType=full", "2026-12-08"),
    "sbp_remittances_by_country_monthly.xlsx":
        ("https://www.sbp.org.pk/assets/document/Homeremit_Arch.xlsx", "2026-12-08"),
    "sbp_pkr_usd_monthly.xls":
        ("https://www.sbp.org.pk/assets/document/IBF_Arch.xls", "2026-12-08"),
    "WEOOct2026all.xlsx":
        ("https://data.imf.org/-/media/iData/External-Storage/Documents/0FA3DC49A04D446E9D69DBEB29979E1C/en/WEOOct2026all.xlsx",
         "2026-12-09"),
    "October 2026 WEO Database Appendix.pdf":
        ("https://data.imf.org/-/media/iData/External-Storage/Documents/C4182C5C54794FC48892DE8F6C74FF82/en/October-2026-WEO-Database-Appendix.pdf",
         "2026-12-09"),
    "sbp_cpi_monthly_base2016.csv": ("https://easydata.sbp.org.pk/", "2026-12-11"),
    "sbp_cpi_monthly_base2008.csv": ("https://easydata.sbp.org.pk/", "2026-12-11"),
    "sources.txt": ("(provenance notes written by the team)", "2026-12-11"),
    "ne_50m_admin_0_countries.geojson":
        ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson",
         "2026-12-12"),
    "sources_added.txt": ("(provenance notes for files added during the build)", "2026-12-12"),
}

MANIFEST = RAW / "MANIFEST.csv"


def sha256(path: Path) -> str:
    """Return the hex sha256 of a file, read in 1 MB chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def count_rows(path: Path) -> int | None:
    """Count data rows: CSV rows below the header (WDI wide files skip 4 title rows),
    Excel = non-empty rows summed over all sheets, text = lines, PDF = page count."""
    suf = path.suffix.lower()
    if suf == ".csv":
        skip = 4 if path.name.startswith("API_") else 0
        return len(pd.read_csv(path, skiprows=skip, encoding="utf-8-sig"))
    if suf in (".xlsx", ".xls"):
        sheets = pd.read_excel(path, sheet_name=None, header=None)
        return int(sum(len(df.dropna(how="all")) for df in sheets.values()))
    if suf == ".geojson":
        import json
        return len(json.loads(path.read_text(encoding="utf-8"))["features"])
    if suf == ".txt":
        return len(path.read_text(encoding="utf-8").splitlines())
    if suf == ".pdf":
        from pypdf import PdfReader
        return len(PdfReader(path).pages)
    return None


def build_manifest() -> pd.DataFrame:
    """Scan data/raw (excluding the manifest itself) and write MANIFEST.csv."""
    rows = []
    for p in sorted(RAW.rglob("*")):
        if not p.is_file() or p.name == "MANIFEST.csv":
            continue
        rel = p.relative_to(RAW).as_posix()
        url, date = SOURCES.get(rel, ("UNKNOWN", ""))
        rows.append({
            "filename": rel,
            "source_url": url,
            "download_date": date,
            "size_bytes": p.stat().st_size,
            "sha256": sha256(p),
            "row_count": count_rows(p),
            "row_count_unit": {"csv": "data rows", "xlsx": "non-empty rows (all sheets)",
                               "xls": "non-empty rows (all sheets)", "txt": "lines",
                               "pdf": "pages", "geojson": "features"}.get(p.suffix.lower().lstrip("."), ""),
        })
    df = pd.DataFrame(rows)
    df.to_csv(MANIFEST, index=False)
    return df


def verify_manifest() -> list[str]:
    """Return a list of mismatches between MANIFEST.csv and the files on disk (empty = OK)."""
    m = pd.read_csv(MANIFEST)
    problems = []
    for r in m.itertuples():
        p = RAW / r.filename
        if not p.exists() and left_out(p):
            continue                                   # public copy without PDFs; the download link is in the manifest
        if not p.exists():
            problems.append(f"missing: {r.filename}")
        elif sha256(p) != r.sha256:
            problems.append(f"hash mismatch: {r.filename}")
    on_disk = {p.relative_to(RAW).as_posix() for p in RAW.rglob("*") if p.is_file() and p.name != "MANIFEST.csv"}
    for extra in sorted(on_disk - set(m.filename)):
        problems.append(f"not in manifest: {extra}")
    return problems


if __name__ == "__main__":
    print(build_manifest().to_string())
