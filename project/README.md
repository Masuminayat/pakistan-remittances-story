# Pakistan's Remittances and Macroeconomic Performance Compared with South Asia

*An Interactive Multi-Source Visual Analytics Dashboard and Data Storytelling Product*

DS-360 Data Visualization semester project. Air University Islamabad, BS Data Science (5th semester), Fall 2026.
Instructor: Dr. Faiza Qamar. Group **Jihad bil Data**: Zaheem Sajid, Masum Abbas, Asfaar Maham Ghazi.

This page is the technical guide. The overview with pictures is the [README at the top of the repository](../README.md).

## What it is
- A reproducible **Python pipeline** that cleans and integrates seven official sources: World Bank WDI (all 1,498
  Pakistan indicators + peer remittances), OWID, IMF WEO Oct 2026, and SBP (monthly corridor remittances, PKR/USD, CPI).
- **Analysis notebooks** answering seven questions (Q1–Q7): trajectory, corridors, seasonality/Eid, macro sensitivity,
  South Asia peer benchmarking, IMF outlook, and a PCA-based Economic Health Index, plus SARIMA and Prophet forecasts.
- A five-page **Power BI** report with drill-through on a star-schema model (`powerbi/DS360_Remittances.pbip`).
- An interactive **Plotly.js web story** (`web/`) with a corridor flow map, an animated bubble chart and radar scorecards.

Peers: India, Bangladesh, Sri Lanka, Nepal and Egypt, plus the World Bank South Asia aggregate (SAS).

## How to run
```powershell
# from the repository root (DV/)
py -3.12 -m venv .venv            # or: python -m venv .venv  (Python 3.12)
mkdir sandbox, course_material\lectures, course_material\notes, course_material\assignments, course_material\misc   # local folders, not in git
.\.venv\Scripts\python.exe -m pip install -r project\requirements.txt
cd project
..\.venv\Scripts\python.exe run_pipeline.py   # rebuilds data/interim, data/processed, reports, web/data from raw
..\.venv\Scripts\python.exe -m src.validate_pbir   # once: downloads the Power BI schemas and checks the report files
..\.venv\Scripts\python.exe -m pytest -q      # data-quality, reconciliation and browser tests (Chrome or Edge)
```

### Web story
Online: https://pakistan-remittances-story.netlify.app/

On your own computer:
```powershell
cd project\web
..\..\.venv\Scripts\python.exe -m http.server 8000   # open http://localhost:8000
```

### Power BI
Open `powerbi\DS360_Remittances.pbip` in Power BI Desktop. Then set the Power Query parameter **ProjectRoot** to the
absolute path of this `project` folder (Transform data → Manage parameters), and click Refresh.

## Folder layout
| Folder | Contents |
|---|---|
| `data/raw/` | original downloads, byte-identical, with `MANIFEST.csv` (sha256) and `sources.txt` |
| `data/interim/` | per-source tidy tables |
| `data/processed/` | star-schema dimensions and facts (CSV + Parquet) |
| `notebooks/` | `00_audit`, `01_q1` … `07_q7`, `08_forecast` |
| `src/` | loaders, cleaners, features, models, exporters |
| `tests/` | pytest data-quality and reconciliation tests |
| `reports/` | `figures/`, `results.json` (every key number) |
| `powerbi/` | Power BI project (TMDL model + PBIR report) and theme |
| `web/` | HTML/CSS/JS + Plotly.js story |
| `docs/` | audit, data dictionary, methodology, final report, viva prep |

## Data sources
See `data/raw/sources.txt` and `data/raw/MANIFEST.csv`. World Bank WDI; Our World in Data; IMF World Economic Outlook
(October 2026); State Bank of Pakistan (Economic Data archive `Homeremit_Arch.xlsx` and `IBF_Arch.xls`; EasyData CPI).
