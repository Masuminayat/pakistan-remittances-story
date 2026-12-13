"""Assemble the Power BI report (PBIR): theme, background pictures, pages, visuals, bookmarks.

    python -m src.build_report        # Power BI Desktop must be closed
"""
from __future__ import annotations

import copy
import json
import shutil

from . import style
from .report_art import draw
from .build_pbip import NAME, REPORT, write
from .pbir import BASE, H, W, color, lit, obj
from .report_pages import PAGE_ORDER, PAGES, interactions

INK, C = style.INK, style.CHROME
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
        "textClasses": {"label": text(10, INK["secondary"]), "callout": text(24), "title": text(13, C["title"], semi), "header": text(11, face=semi)},
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": False}], "border": [{"show": False}],         # the cards are part of the page picture
                "title": [{"fontSize": 13, "fontFamily": semi, "fontColor": solid(C["title"]), "alignment": "left", "titleWrap": True}],
                "subTitle": [{"fontSize": 10, "fontColor": solid(C["sub"])}],
                "visualHeader": [{"show": False}],
                "categoryAxis": [{"titleFontSize": 10, "titleColor": solid(INK["secondary"]), "titleFontFamily": style.FONT, "labelColor": solid(INK["secondary"]), "gridlineShow": False, "fontSize": 10}],
                "valueAxis": [{"titleFontSize": 10, "titleColor": solid(INK["secondary"]), "titleFontFamily": style.FONT, "labelColor": solid(INK["secondary"]), "gridlineColor": solid(INK["grid"]), "fontSize": 10}],
                "legend": [{"fontSize": 10, "labelColor": solid(INK["secondary"])}]}},
            "page": {"*": {"background": [{"color": solid(C["page"]), "transparency": 0}]}}}}


def write_bookmarks(pages: list[dict]) -> int:
    """Story mode (the five pages in order), one reset per page, and open/close of the info panel on every page."""
    story, resets, info = [], [], []

    def add(name: str, label: str, page: str, options: dict, section: dict) -> str:
        write(DEF / "bookmarks" / f"{name}.bookmark.json", js({
            "$schema": f"{BASE}/bookmark/1.0.0/schema.json", "displayName": label, "name": name, "options": options,
            "explorationState": {"version": "1.3", "activeSection": page, "sections": {page: {"visualContainers": {}, **section}}}}))
        return name

    for p in (p for p in pages if p.get("story")):
        by = {v["name"]: v for v in p["visuals"]}
        state = {}
        for s in p["defaults"]:
            state[s] = {"singleVisual": {"visualType": "slicer", "objects": {"merge": {"general": by[s]["visual"]["objects"]["general"]}}}}
        opts = {"suppressDisplay": True, "applyOnlyToTargetVisuals": True, "targetVisualNames": p["defaults"]}
        n, t = p["name"], p["title"]
        story.append(add(f"bm_{n}", f"{len(story) + 1}. {t}", n, opts, {"visualContainers": state}))
        resets.append(add(f"bm_{n}_reset", f"Reset: {t}", n, opts, {"visualContainers": state}))
        panel = {"suppressData": True, "applyOnlyToTargetVisuals": True, "targetVisualNames": ["info"] + [v["name"] for v in p["visuals"] if v.get("parentGroupName") == "info"]}
        info.append(add(f"bm_{n}_info", f"Open info: {t}", n, panel, {"visualContainerGroups": {"info": {"isHidden": False}}}))
        info.append(add(f"bm_{n}_info_close", f"Close info: {t}", n, panel, {"visualContainerGroups": {"info": {"isHidden": True}}}))
    write(DEF / "bookmarks" / "bookmarks.json", js({
        "$schema": f"{BASE}/bookmarksMetadata/1.0.0/schema.json",
        "items": [{"name": "story", "displayName": "Story mode", "children": story}, {"name": "resets", "displayName": "Reset buttons", "children": resets},
                  {"name": "panels", "displayName": "Info panel", "children": info}]}))
    return len(story) + len(resets) + len(info)


def background(name: str) -> dict:
    """Page background: the picture of the page from the registered resources."""
    url = {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": name}}}
    return {"objects": {"background": [obj(image={"image": {"name": lit(name), "url": url, "scaling": lit("Fit")}}, color=color(C["page"]), transparency=0.0)]}}


def build() -> dict:
    """Write theme, report.json, pages, visuals and bookmarks; returns counts."""
    res = REPORT / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True, exist_ok=True)
    for old in res.glob("bg_*.png"):
        old.unlink()
    for sub in ("pages", "bookmarks"):
        if (DEF / sub).exists():
            shutil.rmtree(DEF / sub)                                 # generated folders, always rebuilt completely
    ver = {"visual": "1.8.95", "report": "2.0.95", "page": "1.3.95"}
    pages, n = [f() for f in PAGES], 0
    art = [p for p in pages if "cards" in p]
    for p in art:
        draw(p, PAGE_ORDER, res / f"bg_{p['name']}.png")
    write(res / f"{THEME}.json", js(theme()))
    write(DEF / "version.json", js({"$schema": f"{BASE}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}))
    write(DEF / "report.json", js({
        "$schema": f"{BASE}/report/3.0.0/schema.json",
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": ver, "type": "SharedResources"},
                            "customTheme": {"name": f"{THEME}.json", "reportVersionAtImport": ver, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": f"{THEME}.json", "path": f"{THEME}.json", "type": "CustomTheme"}]
                              + [{"name": f"bg_{p['name']}.png", "path": f"bg_{p['name']}.png", "type": "Image"} for p in art]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True}}))
    for p in pages:
        wd, ht = p.get("size", (W, H))
        pj = {"$schema": f"{BASE}/page/2.0.0/schema.json", "name": p["name"], "displayName": p["title"], "displayOption": "FitToPage",
              "height": ht, "width": wd, **p.get("extra", {}), **(background(f"bg_{p['name']}.png") if p in art else {})}
        if links := interactions(p):
            pj["visualInteractions"] = links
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
