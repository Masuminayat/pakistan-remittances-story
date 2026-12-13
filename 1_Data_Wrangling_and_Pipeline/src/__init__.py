"""DS-360 remittances project: one Python package, `src`, whose modules stand in three folders.

1_Data_Wrangling_and_Pipeline/src     loaders, cleaning, features, star schema, scorecard limits, web data
2_Statistical_Analysis_and_ML/src     seasonality, sensitivity, PCA, forecast, charts, results
Secondary_Files/build_tools           generators of the dashboard, the web page and the documents (not needed here and not in the online copy)

The lines below join the folders, so `from src import forecast` works wherever the file is.
"""
from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parents[2]
__path__ += [str(p) for p in (_ROOT / "2_Statistical_Analysis_and_ML" / "src", _ROOT / "Secondary_Files" / "build_tools") if p.is_dir()]
