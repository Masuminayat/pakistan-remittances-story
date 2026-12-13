"""Generate the Power BI project (3_Core_Analytical_Dashboard/power_bi_project/DS360_Remittances.pbip): TMDL semantic model from the processed tables.

    python -m src.build_pbip            # (re)write the semantic model; Power BI Desktop must be closed

* Tables, types and descriptions come from data/processed/*.parquet + build_tools/data_dictionary.py, measures from
  build_tools/pbi_measures.py, colours from src/style.py: the model cannot drift from the pipeline.
* Power Query reads the CSVs through one text parameter, `ProjectRoot` (the only absolute path in the project).
  To repoint it: Power BI Desktop → Transform data → Edit parameters → ProjectRoot = your `project` folder.
* Identifiers (lineage tags) are derived from names, so regenerating gives identical files (clean git diffs).
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import pandas as pd

from .data_dictionary import TABLES, describe
from .paths import PIPELINE, POWERBI, PROCESSED
from .pbi_measures import measures

PBI = POWERBI
NAME = "DS360_Remittances"
MODEL = PBI / f"{NAME}.SemanticModel"
REPORT = PBI / f"{NAME}.Report"
NS = uuid.uuid5(uuid.NAMESPACE_URL, "ds360-remittances-powerbi")

# (from table, from column) → (to table, to column): many → one, single direction, all active.
# dim_fy → dim_date is an outrigger, so one fiscal-year slicer filters monthly and FY facts alike.
RELATIONSHIPS = [
    ("dim_date", "fy_end_year", "dim_fy", "fy_end_year"),
    ("fact_remit_monthly", "date_key", "dim_date", "date_key"),
    ("fact_remit_monthly", "corridor", "dim_corridor", "corridor"),
    ("fact_remit_fy", "fy_end_year", "dim_fy", "fy_end_year"),
    ("fact_remit_fy", "corridor", "dim_corridor", "corridor"),
    ("fact_remit_concentration_monthly", "date_key", "dim_date", "date_key"),
    ("fact_remit_concentration_fy", "fy_end_year", "dim_fy", "fy_end_year"),
    ("fact_pk_monthly", "date_key", "dim_date", "date_key"),
    ("fact_seasonality_monthly", "date_key", "dim_date", "date_key"),
    ("fact_rolling_correlation", "date_key", "dim_date", "date_key"),
    ("fact_forecast", "date_key", "dim_date", "date_key"),
    ("fact_macro_annual", "iso3", "dim_country", "iso3"),
    ("fact_macro_annual", "indicator_code", "dim_indicator", "indicator_code"),
    ("fact_macro_annual", "year", "dim_year", "year"),
    ("fact_weo", "entity_id", "dim_country", "iso3"),
    ("fact_weo", "indicator_code", "dim_indicator", "indicator_code"),
    ("fact_weo", "year", "dim_year", "year"),
    ("fact_pca_scores", "year", "dim_year", "year"),
    ("pca_loadings", "indicator_code", "pca_features", "indicator_code"),
]
KEYS = {"dim_date": "date", "dim_fy": "fy_end_year", "dim_year": "year", "dim_country": "iso3", "dim_corridor": "corridor",
        "dim_indicator": "indicator_code", "pca_features": "indicator_code", "dim_kpi": "kpi_id", "dim_metric": "metric_id"}
SORT_BY = {("dim_date", "year_month"): "date_key", ("dim_date", "month_name"): "month_num",
           ("dim_date", "month_short"): "fiscal_month_num", ("dim_date", "fy_label"): "fy_end_year",
           ("dim_date", "fiscal_quarter"): "fiscal_month_num_q", ("dim_fy", "fy_label"): "fy_end_year",
           ("dim_country", "country"): "sort_order", ("dim_corridor", "corridor"): "sort_order",
           ("dim_corridor", "chart_group"): "chart_order",
           ("dim_kpi", "kpi_name"): "sort_order", ("dim_metric", "metric_name"): "sort_order", ("pca_variance", "component"): "component_num"}
SORT_BY.pop(("dim_date", "fiscal_quarter"))                      # FQ1…FQ4 already sort alphabetically
# Dimension columns that only serve keys, sorting or formatting.
HIDE = {"date_key", "sort_order", "chart_order", "month_index", "month_num", "quarter_num", "fiscal_month_num", "raw_names", "decimals",
        "component_num"}
FOLDERS = {"eid": "Islamic calendar", "ramadan": "Islamic calendar", "break_": "Series breaks and flags", "is_": "Series breaks and flags",
           "rda_": "Series breaks and flags", "fiscal": "Fiscal calendar", "fy_": "Fiscal calendar"}
LAG_TABLE = "param_lag"


def tag(*parts: str) -> str:
    """Stable lineage tag."""
    return str(uuid.uuid5(NS, "/".join(parts)))


def q(name: str) -> str:
    """Quote a TMDL identifier when needed."""
    return name if name.replace("_", "").isalnum() and name.isascii() else "'" + name.replace("'", "''") + "'"


def kind(s: pd.Series) -> tuple[str, str]:
    """(TMDL data type, Power Query type) of a column."""
    if pd.api.types.is_bool_dtype(s):
        return "boolean", "type logical"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "dateTime", "type date"
    if pd.api.types.is_integer_dtype(s):
        return "int64", "Int64.Type"
    if pd.api.types.is_float_dtype(s):
        return "double", "type number"
    return "string", "type text"


def table_tmdl(name: str) -> str:
    """TMDL of one imported table."""
    df = pd.read_parquet(PROCESSED / f"{name}.parquet")
    role, desc = TABLES[name]
    fact = role == "Fact" and not name.startswith(("analysis_", "pca_"))
    out = [f"/// {desc}", f"table {name}", f"\tlineageTag: {tag(name)}"]
    if name == "dim_date":
        out.append("\tdataCategory: Time")
    out.append("")
    types = []
    for c in df.columns:
        t, mtype = kind(df[c])
        types.append(f'{{"{c}", {mtype}}}')
        out += [f"\t/// {describe(c)}", f"\tcolumn {q(c)}", f"\t\tdataType: {t}"]
        if KEYS.get(name) == c:
            out.append("\t\tisKey")
        if fact or c in HIDE or (name.startswith("dim_") and c.endswith("_index")):
            out.append("\t\tisHidden")
        if t == "dateTime":
            out.append("\t\tformatString: yyyy-mm-dd")
        elif t == "int64":
            out.append("\t\tformatString: 0")
        if c in ("lat", "lon"):
            out.append(f"\t\tdataCategory: {'Latitude' if c == 'lat' else 'Longitude'}")
        if name == "dim_date":
            f = next((v for k, v in FOLDERS.items() if k in c), None)
            if f:
                out.append(f"\t\tdisplayFolder: {f}")
        out += [f"\t\tlineageTag: {tag(name, c)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {c}"]
        if (name, c) in SORT_BY:
            out.append(f"\t\tsortByColumn: {SORT_BY[(name, c)]}")
        out.append("")
    cols = ", ".join(types)
    out += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f'\t\t\t\t    Source = Csv.Document(File.Contents(ProjectRoot & "\\data\\processed\\{name}.csv"), '
            f'[Delimiter = ",", Columns = {df.shape[1]}, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "\t\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            '\t\t\t\t    Blanks = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),',
            f'\t\t\t\t    Typed = Table.TransformColumnTypes(Blanks, {{{cols}}}, "en-US")',
            "\t\t\t\tin", "\t\t\t\t    Typed", ""]
    return "\n".join(out)


def measures_tmdl() -> str:
    """The dedicated _Measures table."""
    out = ["/// Home of every DAX measure (no data).", "table _Measures", f"\tlineageTag: {tag('_Measures')}", ""]
    for x in measures():
        out.append(f"\t/// {x['desc']}")
        lines = x["dax"].splitlines()
        if len(lines) == 1:
            out.append(f"\tmeasure {q(x['name'])} = {lines[0]}")
        else:
            out += [f"\tmeasure {q(x['name'])} ="] + [("\t\t\t" + ln.rstrip()) if ln.strip() else "" for ln in lines]
        if x["format"]:
            f = x["format"]                                     # TMDL: a value that starts with a quote must itself be quoted
            out.append("\t\tformatString: " + ('"' + f.replace('"', '""') + '"' if f.startswith('"') else f))
        if x["hidden"]:
            out.append("\t\tisHidden")
        out += [f"\t\tdisplayFolder: {x['folder']}", f"\t\tlineageTag: {tag('_Measures', x['name'])}", ""]
    out += ["\tcolumn Placeholder", "\t\tdataType: string", "\t\tisHidden", f"\t\tlineageTag: {tag('_Measures', 'col')}",
            "\t\tsummarizeBy: none", "\t\tisNameInferred", "\t\tsourceColumn: [Placeholder]", "",
            "\tpartition _Measures = calculated", "\t\tmode: import",
            '\t\tsource = DATATABLE ( "Placeholder", STRING, { { "" } } )', ""]
    return "\n".join(out)


def lag_tmdl() -> str:
    """What-if style parameter: lag 0–6 months."""
    return "\n".join([
        "/// Lag selector (0–6 months) for the sensitivity page.", f"table {LAG_TABLE}", f"\tlineageTag: {tag(LAG_TABLE)}", "",
        "\t/// Months by which the macro driver leads remittances.", "\tcolumn 'Lag (months)'", "\t\tdataType: int64",
        "\t\tformatString: 0", f"\t\tlineageTag: {tag(LAG_TABLE, 'lag')}", "\t\tsummarizeBy: none", "\t\tisNameInferred",
        "\t\tsourceColumn: [Lag (months)]", "", f"\tpartition {LAG_TABLE} = calculated", "\t\tmode: import",
        '\t\tsource = SELECTCOLUMNS ( GENERATESERIES ( 0, 6, 1 ), "Lag (months)", [Value] )', ""])


def write(path: Path, text: str) -> None:
    """UTF-8, LF, folder created on demand."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def platform(kind_: str) -> str:
    """Fabric .platform metadata file."""
    return json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": kind_, "displayName": NAME},
        "config": {"version": "2.0", "logicalId": tag("platform", kind_)}}, indent=2) + "\n"


def build_model(project_root: str | None = None) -> dict:
    """Write the semantic model folder; returns simple counts."""
    root = project_root or str(PIPELINE)
    d = MODEL / "definition"
    names = list(TABLES)
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    refs = "\n".join(f"ref table {n}" for n in ["_Measures", *names, LAG_TABLE])
    order = json.dumps(["ProjectRoot", *names])
    write(d / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3", "\tdiscourageImplicitMeasures",
        "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        f"annotation PBI_QueryOrder = {order}", "", "annotation __PBI_TimeIntelligenceEnabled = 0", "", refs, ""]))
    write(d / "expressions.tmdl", "\n".join([
        "/// Folder that contains data\\processed. Change it after cloning: Transform data → Edit parameters.",
        f'expression ProjectRoot = "{root}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {tag('ProjectRoot')}", "", "\tannotation PBI_ResultType = Text", ""]))
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {tag('rel', ft, fc, tt)}", f"\tfromColumn: {ft}.{q(fc)}", f"\ttoColumn: {tt}.{q(tc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))
    for n in names:
        write(d / "tables" / f"{n}.tmdl", table_tmdl(n))
    write(d / "tables" / "_Measures.tmdl", measures_tmdl())
    write(d / "tables" / f"{LAG_TABLE}.tmdl", lag_tmdl())
    write(MODEL / "definition.pbism", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.2", "settings": {}}, indent=2) + "\n")
    write(MODEL / ".platform", platform("SemanticModel"))
    return {"tables": len(names) + 2, "measures": len(measures()), "relationships": len(RELATIONSHIPS)}


def build_shell() -> None:
    """Write the .pbip entry file and, if no report exists yet, a one-page empty report (Phase 6 fills it)."""
    write(PBI / f"{NAME}.pbip", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}},
        indent=2) + "\n")
    write(REPORT / "definition.pbir", json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}}, indent=2) + "\n")
    write(REPORT / ".platform", platform("Report"))
    base = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
    d = REPORT / "definition"
    if (d / "report.json").exists():
        return
    write(d / "version.json", json.dumps({"$schema": f"{base}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2) + "\n")
    write(d / "report.json", json.dumps({
        "$schema": f"{base}/report/1.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"}},
        "layoutOptimization": "None"}, indent=2) + "\n")
    write(d / "pages" / "pages.json", json.dumps({"$schema": f"{base}/pagesMetadata/1.0.0/schema.json",
                                                   "pageOrder": ["home"], "activePageName": "home"}, indent=2) + "\n")
    write(d / "pages" / "home" / "page.json", json.dumps({
        "$schema": f"{base}/page/1.0.0/schema.json", "name": "home", "displayName": "Home",
        "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2) + "\n")


if __name__ == "__main__":
    print(build_model())
    build_shell()
