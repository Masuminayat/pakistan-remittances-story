# Pakistan's Remittances and Macroeconomic Performance Compared with South Asia

[![CI](https://github.com/Masuminayat/pakistan-remittances-story/actions/workflows/ci.yml/badge.svg)](https://github.com/Masuminayat/pakistan-remittances-story/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-257de0)
![Licence: MIT](https://img.shields.io/badge/licence-MIT-257de0)

Where do Pakistan's remittances come from, what moves them, and how does Pakistan compare with India, Bangladesh, Sri Lanka, Nepal and
Egypt? This project answers seven questions with official data, as an interactive web story, a Power BI dashboard and a set of notebooks.

**Web story:** https://pakistan-remittances-story.netlify.app/

![Dashboard overview page](project/docs/screenshots/pbi_01_overview.png)

| Corridors and Eid | South Asia and IMF outlook | Health index and forecast |
|---|---|---|
| ![Corridors](project/docs/screenshots/pbi_02_corridors_eid.png) | ![Peers](project/docs/screenshots/pbi_04_south_asia_outlook.png) | ![Forecast](project/docs/screenshots/pbi_05_health_forecast.png) |

## What is inside
| Part | Where | What it does |
|---|---|---|
| Python pipeline | `project/run_pipeline.py`, `project/src/` | Cleans the original files and builds one star schema with one command |
| Notebooks | `project/notebooks/` | One per question, plus the data audit and the forecast (SARIMA and Prophet) |
| Key numbers | `project/reports/results.json` | Every number that appears in the text of the project |
| Power BI | `project/powerbi/DS360_Remittances.pbip` | 5 pages with slicers, drill-through, bookmarks and traffic lights |
| Web story | `project/web/` | Corridor flow map, animated bubble chart, radar scorecards and more, with Plotly.js |
| Tests | `project/tests/` | Data quality, reconciliation between all parts, and browser tests |

How to run it: see the [technical guide](project/README.md).

## Data and licences
The code is under the [MIT licence](LICENSE). The data files belong to their publishers and keep their own terms:

- State Bank of Pakistan: Workers' Remittances, PKR/US$ rates, consumer prices
- World Bank, World Development Indicators (CC BY 4.0)
- International Monetary Fund, World Economic Outlook, October 2026
- Our World in Data: consumer price inflation, GDP per capita
- Natural Earth (public domain)

Download details are in [`sources.txt`](project/data/raw/sources.txt). Forecasts and the Economic Health Index are made by this project and
are not official figures.

## Team
Group **Jihad bil Data**: Zaheem Sajid, Masum Abbas and Asfaar Maham Ghazi. DS-360 Data Visualization, Air University Islamabad, Fall 2026.
Instructor: Dr. Faiza Qamar.
