"""Single writer of results.json, where every key number of the project lives.

Structure: {"<section>": {"<key>": {"value": ..., "unit": "...", "source": "...", "note": "..."}}, "_meta": {...}}
Each notebook replaces its own section with `save_section(...)`, so re-running one notebook never loses the others.
Power BI (Phase 5–6) and the web story (Phase 7) are reconciled against this file.
"""
from __future__ import annotations

import json
import math
from datetime import date

import numpy as np

from .paths import RESULTS_JSON


def _clean(v):
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if math.isnan(float(v)) else round(float(v), 6)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()[:10]
    return v


def R(value, unit: str, source: str, note: str = "") -> dict:
    """One result entry (value + unit + where it came from)."""
    d = {"value": value, "unit": unit, "source": source}
    if note:
        d["note"] = note
    return d


def load() -> dict:
    """Read results.json ({} if missing)."""
    return json.loads(RESULTS_JSON.read_text(encoding="utf-8")) if RESULTS_JSON.exists() else {}


def save_section(section: str, entries: dict) -> dict:
    """Replace one section and rewrite the file (sorted, UTF-8, LF)."""
    res = load()
    cleaned = _clean(entries)
    # The date records a change in content. An identical rebuild may run on
    # another day or in a different time zone, including the CI runner.
    if section in res and "_meta" in res and json.dumps(res[section], sort_keys=True) == json.dumps(cleaned, sort_keys=True):
        return cleaned
    res[section] = cleaned
    res["_meta"] = {"generated": date.today().isoformat(), "generator": "src/results.py via notebooks/*.ipynb",
                    "rule": "every number shown in Power BI, the web story or the report must trace to this file"}
    RESULTS_JSON.write_text(json.dumps(res, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                            encoding="utf-8", newline="\n")
    return res[section]


def get(section: str, key: str):
    """Value of one result."""
    return load()[section][key]["value"]
