# Pakistan's Remittances and Macroeconomic Performance Compared with South Asia

[![CI](https://github.com/Masuminayat/pakistan-remittances-story/actions/workflows/ci.yml/badge.svg)](https://github.com/Masuminayat/pakistan-remittances-story/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-257de0)
![Licence: MIT](https://img.shields.io/badge/licence-MIT-257de0)

Where do Pakistan's remittances come from, what moves them, and how does Pakistan compare with India, Bangladesh, Sri Lanka, Nepal and
Egypt? This project answers seven questions with official data.

**Web story:** https://pakistan-remittances-story.netlify.app/

![Dashboard overview page](3_Core_Analytical_Dashboard/screenshots/pbi_01_overview.png)

## What each folder holds
| Folder | Contents |
|---|---|
| `1_Data_Wrangling_and_Pipeline` | Original downloads (`data/raw`), cleaned tables (`data/cleaned`), star schema (`data/processed`), the data audit and the Python code |
| `2_Statistical_Analysis_and_ML` | One notebook for each question and one for the forecast, their charts, and `results.json` with every key number |
| `3_Core_Analytical_Dashboard` | The Power BI dashboard (4 pages), its screenshots and the Power BI project |
| `4_Interactive_Web_Story` | The website with the flow map, the animated bubble chart and a year-by-year Eid comparison |

## Open the dashboard
1. Open `3_Core_Analytical_Dashboard/power_bi_project/DS360_Remittances.pbip` in Power BI Desktop.
2. Choose Transform data → Edit parameters. `ProjectRoot` must be the full path of the folder `1_Data_Wrangling_and_Pipeline` on your computer.
3. Click **Refresh**. The pages can also be seen without Power BI in `3_Core_Analytical_Dashboard/screenshots`.

The four pages follow one story.

1. **Overview** shows the latest complete year, growth, the share of GDP, five economic signals and the next year’s estimate.
2. **Where and when** ranks senders, compares their shares and counts years when transfers rose before each Eid.
3. **Rupee and peers** compares currency movements with transfers in the same month, ranks countries and shows the IMF growth outlook.
4. **Health and forecast** tracks economic stability and compares test errors and shows a likely range for future transfers.

Choose **FY2022-23** and **Mar** to compare March across years and isolate March 2023 in the scatter. Full-year readings stay annual. **Reset filters** restores **All** on both controls. The annual cards then use the latest complete year and monthly signals use June. The forecast always starts from the latest data.

The Eid bars compare the last two full calendar months before each festival across 21 fiscal years. Transfers rose in 17 years before Fitr and 15 before Adha. The example follows the fiscal year. In FY2025-26, both comparisons fell. Notebook 03 separately estimates an adjusted 30-day effect.

The website follows the same order and adds a corridor flow map, an animated bubble chart and a year selector for Eid.

## Open the website
Use the link above, or start it on your own computer and open http://localhost:8000 :
```powershell
.\.venv\Scripts\python.exe -m http.server 8000 -d 4_Interactive_Web_Story
```

## Run everything again
```powershell
py -3.12 -m venv .venv                                                                  # only the first time
.\.venv\Scripts\python.exe -m pip install -r 1_Data_Wrangling_and_Pipeline\requirements.txt    # only the first time
cd 1_Data_Wrangling_and_Pipeline
..\.venv\Scripts\python.exe run_pipeline.py                                             # raw data → tables → analysis → web data, about 4 minutes
```

## Data and licences
The code is under the [MIT licence](LICENSE). The data files belong to their publishers and keep their own terms: State Bank
of Pakistan; World Bank, World Development Indicators (CC BY 4.0); International Monetary Fund, World Economic Outlook, October 2026; Our World
in Data; Natural Earth (public domain). Download details are in [`sources.txt`](1_Data_Wrangling_and_Pipeline/data/raw/sources.txt).
Forecasts and the Economic Health Index are made by this project and are not official figures.

## Team
Group **Jihad bil Data**: Zaheem Sajid, Masum Abbas and Asfaar Maham Ghazi. DS-360 Data Visualization, Air University Islamabad, Fall 2026.
Instructor: Dr. Faiza Qamar.
