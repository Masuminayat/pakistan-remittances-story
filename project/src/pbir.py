"""Small PBIR (Power BI enhanced report format) writer: typed helpers that return plain dicts.

Only native visuals are used. Every visual must have a title or a text role, and alt text (checked in tests).
"""
from __future__ import annotations

from . import style
from .pbi_measures import measures

BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
MEASURES = {x["name"] for x in measures()}
W, H = 1600, 900                                # page size of the Emerald & Gold design


# ------------------------------------------------------------------------------------------------ expressions
def lit(v) -> dict:
    """Literal expression: text, bool, int (L) or float (D)."""
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, int):
        s = f"{v}L"
    elif isinstance(v, float):
        s = f"{v:g}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hex_: str) -> dict:
    """Solid fill from a hex colour."""
    return {"solid": {"color": lit(hex_)}}


def measure_expr(name: str) -> dict:
    """Expression that returns a measure (dynamic titles, conditional colours)."""
    assert name in MEASURES, name
    return {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": name}}}


def field(ref: str) -> dict:
    """'table[column]' or '[measure]' → field expression."""
    if ref.startswith("["):
        return measure_expr(ref[1:-1])["expr"]
    t, c = ref[:-1].split("[", 1)
    return {"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}


def proj(ref, name: str | None = None) -> dict:
    """One projection (optional display name)."""
    q = f"_Measures.{ref[1:-1]}" if ref.startswith("[") else ref[:-1].replace("[", ".", 1)
    d = {"field": field(ref), "queryRef": q, "nativeQueryRef": name or q.split(".", 1)[1]}
    if name:
        d["displayName"] = name
    if not ref.startswith("["):
        d["active"] = True
    return d


def average(ref: str, name: str) -> dict:
    """Average of a column (Azure Maps needs aggregated coordinates next to a location name)."""
    d = proj(ref, name)
    d.pop("active")
    return {**d, "field": {"Aggregation": {"Expression": d["field"], "Function": 1}}, "queryRef": f"Avg({d['queryRef']})"}


def obj(selector: dict | None = None, **props) -> dict:
    """One formatting object entry."""
    d = {"properties": {k: v if isinstance(v, dict) else lit(v) for k, v in props.items()}}
    if selector:
        d["selector"] = selector
    return d


# ------------------------------------------------------------------------------------------------ filters
def filter_in(ref: str, values: list, name: str, hidden: bool = True) -> dict:
    """Basic 'is one of' filter."""
    t, c = ref[:-1].split("[", 1)
    col = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": c}}
    return {"name": name, "field": field(ref), "type": "Categorical", "isHiddenInViewMode": hidden, "howCreated": "User",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"In": {"Expressions": [col],
                                                       "Values": [[lit(v)["expr"]] for v in values]}}}]}}


def filter_cmp(ref: str, kind: int, value, name: str) -> dict:
    """Comparison filter on a column: kind 1 = >, 2 = ≥, 3 = <, 4 = ≤."""
    t, c = ref[:-1].split("[", 1)
    col = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": c}}
    return {"name": name, "field": field(ref), "type": "Advanced", "isHiddenInViewMode": True, "howCreated": "User",
            "filter": {"Version": 2, "From": [{"Name": "t", "Entity": t, "Type": 0}],
                       "Where": [{"Condition": {"Comparison": {"ComparisonKind": kind, "Left": col, "Right": lit(value)["expr"]}}}]}}


# ------------------------------------------------------------------------------------------------ visuals
def visual(name, vtype, x, y, w, h, roles: dict | None = None, objects: dict | None = None, title=None, subtitle=None,
           alt="", filters: list | None = None, sort: list | None = None, container: dict | None = None, z=1000,
           tab=0, sync: dict | None = None, frame=True) -> dict:
    """Generic visual container. `title` is text or {'measure': name}."""
    assert alt, f"{name}: alt text is mandatory"
    cont: dict = {"general": [obj(altText=alt)]}
    if title:
        cont["title"] = [obj(show=True, text=measure_expr(title["measure"]) if isinstance(title, dict) else title,
                             titleWrap=True)]
    else:
        cont["title"] = [obj(show=False)]
    if subtitle:
        cont["subTitle"] = [obj(show=True, text=measure_expr(subtitle["measure"]) if isinstance(subtitle, dict) else subtitle, titleWrap=True)]
    if not frame:
        cont["background"] = [obj(show=False)]
        cont["border"] = [obj(show=False)]
    cont.update(container or {})
    v: dict = {"visualType": vtype, "objects": objects or {}, "visualContainerObjects": cont, "drillFilterOtherVisuals": True}
    if roles:
        # "active" marks the drill level of an axis. In a table it would hide every column that is not marked.
        drill = {"Category", "Rows", "Columns", "ExplainBy"}
        pick = lambda r, p: p if r in drill else {k: x for k, x in p.items() if k != "active"}
        v["query"] = {"queryState": {r: {"projections": [pick(r, p if isinstance(p, dict) else proj(p)) for p in ps]} for r, ps in roles.items()}}
        if sort:
            v["query"]["sortDefinition"] = {"sort": [{"field": field(r), "direction": d} for r, d in sort], "isDefaultSort": False}
    if sync:
        v["syncGroup"] = sync
    if not v["objects"]:
        v.pop("objects")
    d = {"$schema": f"{BASE}/visualContainer/2.0.0/schema.json", "name": name,
         "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": tab}, "visual": v}
    if filters:
        d["filterConfig"] = {"filters": filters}
    return d


def textbox(name, x, y, w, h, runs: list, alt="", z=2000, align="left", tab=0) -> dict:
    """Static text. runs = list of paragraphs; a paragraph is a list of (text, size pt, colour, bold)."""
    paras = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": style.FONT, "fontSize": f"{s}pt", "color": c,
                                                       **({"fontWeight": "bold"} if b else {})}} for t, s, c, b in p],
              "horizontalTextAlignment": align} for p in runs]
    return visual(name, "textbox", x, y, w, h, objects={"general": [{"properties": {"paragraphs": paras}}]},
                  alt=alt or " ".join(t for p in runs for t, *_ in p)[:240], z=z, tab=tab, frame=False)


def rect(name, x, y, w, h, fill: str, z=0) -> dict:
    """Decorative rectangle (hidden from the tab order)."""
    return visual(name, "shape", x, y, w, h, objects={
        "shape": [obj(tileShape="rectangle")], "fill": [obj({"id": "default"}, show=True, fillColor=color(fill))],
        "outline": [obj(show=False)]}, alt="Decorative background", z=z, tab=-1, frame=False)


def card(name, x, y, w, h, measure: str, label: str, alt: str, size=24, tab=0, colour: str | None = None, z=1000) -> dict:
    """Single-number card: title on top, value below. `colour` = measure that returns the background colour."""
    lab = obj(fontSize=float(size), labelDisplayUnits=1.0, color=color(style.INK["primary"]))
    cont = {"background": [obj(show=True, color={"solid": {"color": measure_expr(colour)}}, transparency=0.0)]} if colour else None
    return visual(name, "card", x, y, w, h, {"Values": [proj(f"[{measure}]")]},
                  {"labels": [lab], "categoryLabels": [obj(show=False)]}, title=label, alt=alt, tab=tab, z=z, container=cont)


def slicer(name, x, y, w, h, ref: str, label: str, alt: str, default=None, single=True, sync: str | None = None,
           filters=None, tab=0, dark=False) -> dict:
    """Dropdown slicer, optionally with a default selection and a sync group. `dark` = colours for the green sidebar."""
    c = style.CHROME
    head, text, box = (c["nav_muted"], "#ffffff", c["selected"]) if dark else (c["sub"], c["title"], c["card"])
    o = {"data": [obj(mode="Dropdown")], "header": [obj(show=True, text=label, fontColor=color(head), textSize=9.0)],
         "items": [obj(fontColor=color(text), background=color(box), textSize=10.0)],
         "selection": [obj(singleSelect=single, selectAllCheckboxEnabled=not single)]}
    if default is not None:
        f = filter_in(ref, default if isinstance(default, list) else [default], "x")["filter"]
        o["general"] = [{"properties": {"filter": {"filter": f}}}]
    return visual(name, "slicer", x, y, w, h, {"Values": [proj(ref, label)]}, o, alt=alt, filters=filters, tab=tab, z=2500,
                  sync={"groupName": sync, "fieldChanges": True, "filterChanges": True} if sync else None)


def series_color(value: str, ref: str, hex_: str, **extra) -> dict:
    """Fixed colour for one legend member (colour follows the entity, never its rank)."""
    t, c = ref[:-1].split("[", 1)
    sel = {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": field(ref), "Right": lit(value)["expr"]}}}]}
    return obj(sel, fill=color(hex_), **extra)


def measure_color(measure: str, hex_: str, **extra) -> dict:
    """Fixed colour for one measure series."""
    return obj({"metadata": f"_Measures.{measure}"}, fill=color(hex_), **extra)


def axis(title: str | None = None, show=True, **kw) -> list:
    """Axis formatting with a mandatory title unless hidden; `title` is text or {'measure': name}."""
    text = measure_expr(title["measure"]) if isinstance(title, dict) else title
    return [obj(show=show, showAxisTitle=bool(title), **({"titleText": text} if title else {}), **kw)]


def button(name, x, y, w, h, text: str, alt: str, link: dict, tab=0, dark=False, margin=0) -> dict:
    """Action button; link = properties of the visualLink object (type, bookmark, ...). `dark` = text on the green sidebar."""
    c = style.CHROME
    fill = [obj(show=True), obj({"id": "default"}, fillColor=color(c["sidebar"] if dark else c["card"]), transparency=100.0 if dark else 0.0),
            obj({"id": "hover"}, fillColor=color(c["selected"] if dark else c["chip"]), transparency=60.0 if dark else 0.0)]
    v = visual(name, "actionButton", x, y, w, h, objects={
        "icon": [obj(show=False)],
        "text": [obj(show=True), obj({"id": "default"}, text=text, fontSize=9.5, fontColor=color(c["nav"] if dark else c["title"]),
                                     **({"horizontalAlignment": "left", "leftMargin": margin} if margin else {}))],
        "fill": fill, "outline": [obj(show=not dark), obj({"id": "default"}, lineColor=color(c["border"]), weight=1.0)]},
        alt=alt, z=2600, tab=tab, container={"visualLink": [obj(show=True, **link)]}, frame=False)
    v["howCreated"] = "InsertVisualButton"
    return v


def live_text(name, x, y, w, h, measure: str, alt: str, size=10.0, hex_: str | None = None, bold=False, tab=0, z=1000, align="left",
              fill: str | None = None, fill_measure: str | None = None, text_measure: str | None = None, radius=13, filters=None) -> dict:
    """Text that comes from a measure: an empty shape whose title is the measure (wraps, left-aligned, any size)."""
    ink = {"solid": {"color": measure_expr(text_measure)}} if text_measure else color(hex_ or style.CHROME["title"])
    title = obj(show=True, text=measure_expr(measure), titleWrap=True, fontSize=float(size), fontColor=ink, alignment=align,
                fontFamily="Segoe UI Semibold" if bold else style.FONT)
    cont = {"title": [title]}
    if fill or fill_measure:
        cont["background"] = [obj(show=True, color={"solid": {"color": measure_expr(fill_measure)}} if fill_measure else color(fill), transparency=0.0)]
        cont["border"] = [obj(show=True, color={"solid": {"color": measure_expr(fill_measure)}} if fill_measure else color(fill), radius=float(radius))]
    return visual(name, "shape", x, y, w, h, objects={
        "shape": [obj(tileShape="rectangle")], "fill": [obj(show=False)], "outline": [obj(show=False)]},
        alt=alt, z=z, tab=tab, frame=False, container=cont, filters=filters)


def number(name, x, y, w, h, measure: str, label: str | None, alt: str, size=17.0, hex_: str | None = None, tab=0, align="left", z=1000) -> dict:
    """One number (new card visual), optionally with a small label above it; both start at the same edge."""
    c, d = style.CHROME, {"id": "default"}
    return visual(name, "cardVisual", x, y, w, h, {"Data": [proj(f"[{measure}]", label or measure)]}, {
        "value": [obj(d, fontSize=float(size), bold=True, fontFamily=style.FONT, fontColor=color(hex_ or c["title"]), horizontalAlignment=align, labelDisplayUnits=1.0)],
        "label": [obj(d, show=bool(label), **({"position": "aboveValue", "fontSize": 9.0, "fontFamily": style.FONT, "fontColor": color(c["foot"]), "horizontalAlignment": align} if label else {}))],
        "outline": [obj(d, show=False)], "accentBar": [obj(d, show=False)],
        "fillCustom": [obj(show=False)],                                        # without a selector, or the card stays white
        "padding": [obj(d, paddingUniform=0)], "layout": [obj(backgroundShow=False, paddingUniform=0)]},
        alt=alt, tab=tab, z=z, frame=False)


def error_bars(measure: str, low: str, high: str) -> list[dict]:
    """Error bars of a bar chart from two measures with the absolute lower and upper limits."""
    rng = {"kind": "ErrorRange", "explicit": {"isRelative": lit(False), "lowerBound": measure_expr(low), "upperBound": measure_expr(high)}}
    per_bar = {"data": [{"dataViewWildcard": {"matchingOption": 0}}], "metadata": f"_Measures.{measure}"}           # limits differ per bar
    return [obj(per_bar, errorRange=rng),
            obj({"metadata": f"_Measures.{measure}"}, enabled=True, barShow=True, barMatchSeriesColor=False, barColor=color(style.INK["primary"]),
                barWidth=2, markerShow=True, markerSize=8, tooltipShow=True)]


def group(name, x, y, w, h, label: str, members: list[dict], z=8000) -> list[dict]:
    """Hidden group (the info panel). Members get positions relative to the group, as PBIR wants."""
    g = {"$schema": f"{BASE}/visualContainer/2.0.0/schema.json", "name": name,
         "position": {"x": x, "y": y, "z": z, "height": h, "width": w, "tabOrder": 950},
         "visualGroup": {"displayName": label, "groupMode": "ScaleMode"}, "isHidden": True}
    for v in members:
        v["parentGroupName"] = name
    return [g, *members]


def event_lines(events: list[tuple], numeric=False) -> list[dict]:
    """Vertical reference lines: the event annotations of a time series. events = (when, label, side); no side = no label."""
    out = []
    for i, (when, label, *side) in enumerate(events):                          # side = (left|right[, above])
        val = {"expr": {"Literal": {"Value": f"{when}D" if numeric else f"datetime'{when}T00:00:00'"}}}
        out.append(obj({"id": str(i + 1)}, show=True, displayName=label, value=val, lineColor=color(style.OTHER_GREY),
                       transparency=20.0, style="dashed", dataLabelShow=bool(side), dataLabelText="Name",
                       dataLabelColor=color(style.INK["secondary"]), dataLabelHorizontalPosition=side[0] if side else "left",
                       dataLabelVerticalPosition=side[1] if len(side) > 1 else "under"))
    return out


def gradient(measure: str, target: str, limit: float = 20.0) -> dict:
    """Diverging background (red, neutral, blue) of matrix cells, driven by a measure."""
    d = style.DIVERGING
    stop = lambda hex_, v: {"color": lit(hex_)["expr"], "value": lit(float(v))["expr"]}
    rule = {"linearGradient3": {"min": stop(d["neg"], -limit), "mid": stop(d["mid"], 0), "max": stop(d["pos"], limit),
                                "nullColoringStrategy": {"strategy": lit("noColor")["expr"]}}}
    sel = {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"_Measures.{target}"}
    return obj(sel, backColor={"solid": {"color": {"expr": {"FillRule": {"Input": measure_expr(measure)["expr"], "FillRule": rule}}}}})


def measure_fill(target: str, colour_measure: str) -> dict:
    """Background of a table column from a measure that returns a hex colour (text stays in ink for contrast)."""
    sel = {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"_Measures.{target}"}
    return obj(sel, backColor={"solid": {"color": measure_expr(colour_measure)}})
