"""Parameter validation schemas for all 11 general Manim scene templates."""

import math
import re
from typing import Any, Callable


def _clean_str(val: Any, max_len: int = 24, max_words: int = 3) -> str:
    words = str(val or "").strip().split()[:max_words]
    return " ".join(words)[:max_len].strip()


def _safe_float(val: Any, default: float = 0.0, allow_negative: bool = False) -> float:
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(num):
        return default
    if not allow_negative and num < 0:
        return default
    return num


def _safe_int(val: Any, default: int = 0, lo: int = 0, hi: int = 100) -> int:
    try:
        num = int(val)
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, num))


def _safe_hex(val: Any, default: str = "#38BDF8") -> str:
    s = str(val or "").strip()
    return s if re.match(r"^#[0-9A-Fa-f]{6}$", s) else default


def validate_flow_diagram(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    raw_nodes = params.get("nodes") or []
    nodes = [_clean_str(n) for n in raw_nodes if _clean_str(n)][:6]
    if len(nodes) < 2:
        return None
    n_count = len(nodes)

    edges: list[list[int]] = []
    for e in (params.get("edges") or []):
        if isinstance(e, (list, tuple)) and len(e) == 2:
            try:
                u, v = int(e[0]), int(e[1])
            except (TypeError, ValueError):
                continue
            if 0 <= u < n_count and 0 <= v < n_count and u != v:
                edges.append([u, v])
    if not edges:
        edges = [[i, i + 1] for i in range(n_count - 1)]

    hl = []
    for idx in (params.get("highlight_order") or list(range(n_count))):
        try:
            i = int(idx)
        except (TypeError, ValueError):
            continue
        if 0 <= i < n_count and i not in hl:
            hl.append(i)
    if not hl:
        hl = list(range(n_count))

    return {"nodes": nodes, "edges": edges, "highlight_order": hl}


def validate_cycle_diagram(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    steps = [_clean_str(s) for s in (params.get("steps") or []) if _clean_str(s)][:6]
    if len(steps) < 3:
        return None
    return {"steps": steps}


def validate_comparison(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    left_title = _clean_str(params.get("left_title") or "Option A")
    right_title = _clean_str(params.get("right_title") or "Option B")
    left_items = [_clean_str(x) for x in (params.get("left_items") or []) if _clean_str(x)][:4]
    right_items = [_clean_str(x) for x in (params.get("right_items") or []) if _clean_str(x)][:4]
    if not left_items and not right_items:
        return None
    return {
        "left_title": left_title,
        "right_title": right_title,
        "left_items": left_items or ["Item 1"],
        "right_items": right_items or ["Item 1"],
    }


def validate_bar_chart(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    raw_labels = params.get("labels") or []
    raw_values = params.get("values") or []
    pairs = [
        (_clean_str(lbl), _safe_float(val, 0.0, allow_negative=False))
        for lbl, val in zip(raw_labels, raw_values)
        if _clean_str(lbl)
    ][:6]
    if len(pairs) < 2:
        return None
    labels = [p[0] for p in pairs]
    values = [p[1] for p in pairs]
    if max(values) <= 0:
        return None
    unit = _clean_str(params.get("unit") or "", max_len=8, max_words=1)
    hl = _safe_int(params.get("highlight_index", 0), default=0, lo=0, hi=len(labels) - 1)
    return {"labels": labels, "values": values, "unit": unit, "highlight_index": hl}


def validate_line_chart(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    x_labels = [_clean_str(x, max_len=12, max_words=2) for x in (params.get("x_labels") or []) if _clean_str(x)][:8]
    raw_series = params.get("series") or []
    series: list[dict[str, Any]] = []
    for s in raw_series[:2]:
        if not isinstance(s, dict):
            continue
        vals = [_safe_float(v, 0.0, allow_negative=False) for v in (s.get("values") or [])]
        if len(vals) < 2:
            continue
        series.append({
            "name": _clean_str(s.get("name") or f"Series {len(series) + 1}"),
            "values": vals[:8],
        })
    if not series:
        return None
    target_len = min(len(x_labels) if x_labels else 8, min(len(s["values"]) for s in series))
    if target_len < 2:
        return None
    if not x_labels:
        x_labels = [str(i + 1) for i in range(target_len)]
    else:
        x_labels = x_labels[:target_len]
    for s in series:
        s["values"] = s["values"][:target_len]
    return {"x_labels": x_labels, "series": series}


def validate_timeline(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    raw_events = params.get("events") or []
    events: list[dict[str, str]] = []
    for ev in raw_events[:6]:
        if not isinstance(ev, dict):
            continue
        year = _clean_str(ev.get("year") or "", max_len=10, max_words=2)
        label = _clean_str(ev.get("label") or "")
        if year or label:
            events.append({"year": year or f"Step {len(events) + 1}", "label": label or year})
    if len(events) < 3:
        return None
    return {"events": events}


def validate_big_number(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    if "value" not in params:
        return None
    val = _safe_float(params.get("value"), default=-1.0, allow_negative=True)
    if not math.isfinite(val) or (params.get("value") is None):
        return None
    if val < 0:
        val = abs(val)
    prefix = _clean_str(params.get("prefix") or "", max_len=6, max_words=1)
    suffix = _clean_str(params.get("suffix") or "", max_len=8, max_words=1)
    caption = _clean_str(params.get("caption") or "Key Metric")
    return {"prefix": prefix, "value": val, "suffix": suffix, "caption": caption}


def validate_network_graph(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    nodes = [_clean_str(n) for n in (params.get("nodes") or []) if _clean_str(n)][:7]
    if len(nodes) < 3:
        return None
    n_count = len(nodes)
    edges: list[list[int]] = []
    for e in (params.get("edges") or []):
        if isinstance(e, (list, tuple)) and len(e) == 2:
            try:
                u, v = int(e[0]), int(e[1])
            except (TypeError, ValueError):
                continue
            if 0 <= u < n_count and 0 <= v < n_count and u != v:
                edges.append([u, v])
    if not edges:
        edges = [[i, (i + 1) % n_count] for i in range(n_count)]

    hl_path = []
    for idx in (params.get("highlight_path") or list(range(min(3, n_count)))):
        try:
            i = int(idx)
        except (TypeError, ValueError):
            continue
        if 0 <= i < n_count:
            hl_path.append(i)
    if not hl_path:
        hl_path = [0, 1]
    return {"nodes": nodes, "edges": edges, "highlight_path": hl_path}


def validate_wave(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    amp = max(0.2, min(2.0, _safe_float(params.get("amplitude", 1.0), default=1.0)))
    freq = max(0.5, min(5.0, _safe_float(params.get("frequency", 2.0), default=2.0)))
    count = _safe_int(params.get("count", 1), default=1, lo=1, hi=3)
    color = _safe_hex(params.get("color"), default="#38BDF8")
    return {"amplitude": amp, "frequency": freq, "count": count, "color": color}


def validate_orbit(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    raw_bodies = params.get("bodies") or []
    bodies: list[dict[str, Any]] = []
    for idx, b in enumerate(raw_bodies[:4]):
        if not isinstance(b, dict):
            continue
        name = _clean_str(b.get("name") or f"Body {idx + 1}", max_len=14, max_words=2)
        radius = max(0.8, min(4.0, _safe_float(b.get("radius", 1.2 + idx * 0.7), default=1.2 + idx * 0.7)))
        speed = max(0.2, min(4.0, _safe_float(b.get("speed", 1.2 - idx * 0.15), default=1.0)))
        bodies.append({"name": name, "radius": radius, "speed": speed})
    if not bodies:
        return None
    central = _clean_str(params.get("central_label") or "Core", max_len=14, max_words=2)
    return {"bodies": bodies, "central_label": central}


def validate_grid_pattern(params: Any) -> dict[str, Any] | None:
    if not isinstance(params, dict):
        return None
    kind = str(params.get("kind") or "square").strip().lower()
    if kind not in ("square", "hex"):
        kind = "square"
    rows = _safe_int(params.get("rows", 3), default=3, lo=2, hi=5)
    cols = _safe_int(params.get("cols", 4), default=4, lo=2, hi=6)
    hl_cells: list[list[int]] = []
    for c in (params.get("highlight_cells") or []):
        if isinstance(c, (list, tuple)) and len(c) == 2:
            try:
                r_i, c_i = int(c[0]), int(c[1])
            except (TypeError, ValueError):
                continue
            if 0 <= r_i < rows and 0 <= c_i < cols:
                hl_cells.append([r_i, c_i])
    if not hl_cells:
        hl_cells = [[r, c] for r in range(rows) for c in range(cols)]
    return {"kind": kind, "rows": rows, "cols": cols, "highlight_cells": hl_cells}


VALIDATORS: dict[str, Callable[[Any], dict[str, Any] | None]] = {
    "flow_diagram": validate_flow_diagram,
    "cycle_diagram": validate_cycle_diagram,
    "comparison": validate_comparison,
    "bar_chart": validate_bar_chart,
    "line_chart": validate_line_chart,
    "timeline": validate_timeline,
    "big_number": validate_big_number,
    "network_graph": validate_network_graph,
    "wave": validate_wave,
    "orbit": validate_orbit,
    "grid_pattern": validate_grid_pattern,
}

TEMPLATE_NAMES = tuple(VALIDATORS.keys())


def validate_visual_params(template: str, params: Any) -> dict[str, Any] | None:
    """Validate params for a named general Manim template; returns None if invalid."""
    fn = VALIDATORS.get(str(template or "").strip().lower())
    if fn is None:
        return None
    return fn(params)
