"""Assemble the Power BI report (PBIR): theme, pages, visuals, bookmarks.

    python -m src.build_report        # Power BI Desktop must be closed
"""
from __future__ import annotations

import copy
import json
import shutil

from . import style
from .build_pbip import NAME, REPORT, write
from .pbir import BASE, H, W
from .report_pages import PAGES

INK = style.INK
THEME = f"{NAME}_theme"
DEF = REPORT / "definition"


def js(o) -> str:
    """Pretty JSON, LF, UTF-8."""
    return json.dumps(o, indent=2, ensure_ascii=False) + "\n"


def theme() -> dict:
    """Custom theme from src/style.py (same colours as notebooks and web)."""
    c = style.COUNTRY_COLORS
    solid = lambda h: {"solid": {"color": h}}
    text = lambda size, col=INK["primary"], face=style.FONT: {"fontSize": size, "fontFace": face, "color": col}
    semi = "Segoe UI Semibold"
    return {
        "name": THEME,
        "dataColors": [c[k] for k in ("PAK", "IND", "BGD", "LKA", "NPL", "EGY", "PEER_COMPOSITE")] + [style.CORRIDOR_COLORS["Malaysia"]],
        "good": style.STATUS["good"], "neutral": style.STATUS["warning"], "bad": style.STATUS["critical"],
        "maximum": style.SEQ_BLUE[-1], "center": style.DIVERGING["mid"], "minimum": style.SEQ_BLUE[0],
        "background": INK["surface"], "foreground": INK["primary"], "tableAccent": style.PAKISTAN,
        "textClasses": {"label": text(10, INK["secondary"]), "callout": text(24), "title": text(11, face=semi), "header": text(11, face=semi)},
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": True, "color": solid(INK["surface"]), "transparency": 0}],
                "border": [{"show": True, "color": solid(INK["grid"]), "radius": 4}],
                "title": [{"fontSize": 11, "fontFamily": semi, "fontColor": solid(INK["primary"]), "alignment": "left", "titleWrap": True}],
                "subTitle": [{"fontSize": 9, "fontColor": solid(INK["secondary"])}],
                "visualHeader": [{"show": False}],
                "categoryAxis": [{"labelColor": solid(INK["secondary"]), "gridlineShow": False, "fontSize": 9}],
                "valueAxis": [{"labelColor": solid(INK["secondary"]), "gridlineColor": solid(INK["grid"]), "fontSize": 9}],
                "legend": [{"fontSize": 9, "labelColor": solid(INK["secondary"])}]}},
            "page": {"*": {"background": [{"color": solid(INK["page"]), "transparency": 0}]}}}}


def write_bookmarks(pages: list[dict]) -> int:
    """One bookmark per story or slicer page: opens it with its default slicers (story mode and Reset buttons)."""
    story, other = [], []
    for p in pages:
        if not (p.get("story") or p.get("defaults")):
            continue
        by = {v["name"]: v for v in p["visuals"]}
        state = {}
        for s in p.get("defaults", []):
            g = by[s]["visual"]["objects"].get("general")
            change = {"merge": {"general": g}} if g else {"merge": {"general": [{"properties": {}}]}}   # empty = all
            state[s] = {"singleVisual": {"visualType": "slicer", "objects": change}}
        name, is_story = f"bm_{p['name']}", p.get("story")
        label = f"{len(story) + 1}. {p['title']}" if is_story else f"Reset {p['title']}"
        (story if is_story else other).append(name)
        opts = {"suppressDisplay": True, **({"applyOnlyToTargetVisuals": True, "targetVisualNames": p["defaults"]} if p.get("defaults") else {"suppressData": True})}
        write(DEF / "bookmarks" / f"{name}.bookmark.json", js({
            "$schema": f"{BASE}/bookmark/1.0.0/schema.json", "displayName": label, "name": name, "options": opts,
            "explorationState": {"version": "1.3", "activeSection": p["name"], "sections": {p["name"]: {"visualContainers": state}}}}))
    write(DEF / "bookmarks" / "bookmarks.json", js({
        "$schema": f"{BASE}/bookmarksMetadata/1.0.0/schema.json",
        "items": [{"name": "story", "displayName": "Story mode", "children": story}] + [{"name": o} for o in other]}))
    return len(story) + len(other)


def build() -> dict:
    """Write theme, report.json, pages, visuals and bookmarks; returns counts."""
    for sub in ("pages", "bookmarks"):
        if (DEF / sub).exists():
            shutil.rmtree(DEF / sub)                                 # generated folders, always rebuilt completely
    ver = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    write(REPORT / "StaticResources" / "RegisteredResources" / f"{THEME}.json", js(theme()))
    write(DEF / "version.json", js({"$schema": f"{BASE}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}))
    write(DEF / "report.json", js({
        "$schema": f"{BASE}/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": ver, "type": "SharedResources"},
                            "customTheme": {"name": f"{THEME}.json", "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": f"{THEME}.json", "path": f"{THEME}.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}}))
    pages, n = [f() for f in PAGES], 0
    for p in pages:
        wd, ht = p.get("size", (W, H))
        pj = {"$schema": f"{BASE}/page/2.0.0/schema.json", "name": p["name"], "displayName": p["title"], "displayOption": "FitToPage",
              "height": ht, "width": wd, **p.get("extra", {})}
        if p.get("interactions"):
            pj["visualInteractions"] = p["interactions"]
        write(DEF / "pages" / p["name"] / "page.json", js(pj))
        names = [v["name"] for v in p["visuals"]]
        assert len(names) == len(set(names)), p["name"]
        for v in map(copy.deepcopy, p["visuals"]):
            for f in v.get("filterConfig", {}).get("filters", []):   # filter names must be unique across the report
                f["name"] = f"{p['name']}_{v['name']}_{f['name']}"
            write(DEF / "pages" / p["name"] / "visuals" / v["name"] / "visual.json", js(v))
            n += 1
    order = [p["name"] for p in pages]
    write(DEF / "pages" / "pages.json", js({"$schema": f"{BASE}/pagesMetadata/1.0.0/schema.json", "pageOrder": order, "activePageName": order[0]}))
    return {"pages": len(pages), "visuals": n, "bookmarks": write_bookmarks(pages)}


if __name__ == "__main__":
    print(build())
