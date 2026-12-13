# Developer guide

This folder holds what is needed to change or check the project, not to read it. The overview is the [README at the top](../README.md).

## Folders
| Folder | Contents |
|---|---|
| `tests/` | Data quality, reconciliation between all products, and browser tests |
| `build_tools/` | Generators of the notebooks, the Power BI model and report, the web page and the documents, with their templates |
| `audit_logs/` | Results of the data audit, missing-value log, row counts, reconciliation tables |
| `power_bi_checks/` | DAX queries and their stored answers |
| `docs/` | Working documents and pictures of the web story |

## How the code is organised
All modules belong to one Python package, `src`. Its files stand in three folders: `1_Data_Wrangling_and_Pipeline/src` (loaders, cleaning, star
schema), `2_Statistical_Analysis_and_ML/src` (seasonality, sensitivity, PCA, forecast) and `build_tools`. The file
`1_Data_Wrangling_and_Pipeline/src/__init__.py` joins them. Run every command from `1_Data_Wrangling_and_Pipeline`:

```powershell
cd 1_Data_Wrangling_and_Pipeline
..\.venv\Scripts\python.exe run_pipeline.py                  # raw data → cleaned → processed → analysis → web data
..\.venv\Scripts\python.exe -m src.build_products            # data dictionary, Power BI project, web page, documents
..\.venv\Scripts\python.exe -m src.build_notebooks           # only after a change in build_tools/nbdefs
..\.venv\Scripts\python.exe -m src.validate_pbir             # checks the report files against Microsoft's schemas (downloads them once)
..\.venv\Scripts\python.exe -m pytest -q ..\Secondary_Files\tests   # needs Chrome or Edge
```

## What is generated
Change the generator, not the file: notebooks (`build_tools/nbdefs`), the Power BI project (`pbi_measures.py`, `report_pages.py`), `index.html`
(`build_tools/web_template`) and the documents (`build_tools/docs_template`). A test compares the files with their generators. Close Power BI
Desktop before you build the dashboard, and open the project again afterwards.

## Data
The raw files are never changed. Their checksums are in [`MANIFEST.csv`](../1_Data_Wrangling_and_Pipeline/data/raw/MANIFEST.csv).
