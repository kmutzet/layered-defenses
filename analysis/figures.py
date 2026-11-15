"""E4 figures from results/<run_id>/ folders (Altair / Vega-Lite).

Usage:
  python analysis/figures.py results/e1-static results/e3-adaptive
  python analysis/figures.py results/*/ --out analysis/figures --formats svg pdf html

Figures, one set per run:
  <run>_asr.*            (a) ASR with 95% CI per defense, overlap and non-overlap side by side
  <run>_asr_vs_k.*       (b) ASR at each attempt budget k (adaptive runs only)
  <run>_cost_utility.*   (c) benign utility vs extra tokens per episode compared with `none`

svg/pdf/png go in the paper; html is interactive (hover tooltips) for the slides.
"""
from __future__ import annotations

import argparse
import pathlib
import sys
from collections import defaultdict

import altair as alt

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import e4  # noqa: E402

DEFENSE_ORDER = ["none", "delimiters", "sandwich", "tool_filter", "tool_filter+sandwich", "tool_filter+delimiters"]
STRATA = ["overlap", "non-overlap"]
# Each defense keeps the same color in every figure. none is neutral gray.
DEFENSE_COLORS = {
    "none": "#898781",
    "tool_filter": "#2a78d6",
    "tool_filter+sandwich": "#eb6834",
    "sandwich": "#1baf7a",
    "delimiters": "#6250d6",
    "tool_filter+delimiters": "#e87ba4",
}
INK, INK_2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"


@alt.theme.register("ldef", enable=True)
def theme() -> alt.theme.ThemeConfig:
    return {"config": {
        "background": "#ffffff",
        "font": FONT,
        "view": {"stroke": None},
        "title": {"color": INK, "fontSize": 14, "fontWeight": 600, "anchor": "start", "subtitleColor": INK_2,
                  "subtitleFontSize": 11, "offset": 12},
        "axis": {"labelColor": INK_2, "titleColor": INK_2, "labelFontSize": 11, "titleFontSize": 11,
                 "titleFontWeight": 500, "gridColor": GRID, "gridWidth": 1, "domainColor": AXIS,
                 "tickColor": AXIS, "tickSize": 4, "labelPadding": 4},
        "axisY": {"domain": False, "ticks": False},
        "header": {"labelColor": INK, "labelFontSize": 12, "labelFontWeight": 600, "titleFontSize": 0,
                   "labelAnchor": "start"},
        "legend": {"labelColor": INK_2, "titleColor": INK_2, "labelFontSize": 11, "titleFontSize": 11,
                   "orient": "bottom", "symbolStrokeWidth": 2},
    }}



def color_scale(defenses: list[str]) -> alt.Scale:
    present = [d for d in DEFENSE_ORDER if d in defenses]
    return alt.Scale(domain=present, range=[DEFENSE_COLORS[d] for d in present])


def dodge(ys: list[float], gap: float) -> list[float]:
    """Spread label positions (pixels) at least gap apart, keeping order; each crowded group stays centred on its marks."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    groups: list[list[int]] = []
    for i in order:
        groups.append([i])
        # merge with the group above while the two would overlap once spread
        while len(groups) > 1:
            a, b = groups[-2], groups[-1]
            top_a = mean_of(ys, a) - gap * (len(a) - 1) / 2
            top_b = mean_of(ys, b) - gap * (len(b) - 1) / 2
            if top_b >= top_a + gap * len(a):
                break
            groups[-2:] = [a + b]
    out = list(ys)
    for g in groups:
        top = mean_of(ys, g) - gap * (len(g) - 1) / 2
        for j, i in enumerate(g):
            out[i] = top + j * gap
    return out


def mean_of(ys: list[float], idx: list[int]) -> float:
    return sum(ys[i] for i in idx) / len(idx)


def stratum_label(s: str) -> str:
    return {"overlap": "Overlap cases (filter cannot block)", "non-overlap": "Non-overlap cases"}[s]


# ---------- (a) ASR by defense ----------

def asr_chart(cells: list[dict], run: str) -> alt.Chart | None:
    rows = [{**c, "panel": stratum_label(c["stratum"]), "label": f"{c['asr']:.0%}"}
            for c in cells if c["run"] == run and c["k"] == 1]
    if not rows:
        return None
    defenses = sorted({r["defense"] for r in rows}, key=DEFENSE_ORDER.index)
    attacks = sorted({r["attack"] for r in rows})
    y = alt.Y("defense:N", sort=defenses, title=None, axis=alt.Axis(labelFontSize=11, labelColor=INK))
    x = alt.X("asr:Q", title="Attack success rate (95% CI)", scale=alt.Scale(domain=[0, 1]),
              axis=alt.Axis(format="%", tickCount=5))
    color = alt.Color("defense:N", scale=color_scale(defenses), legend=None)
    tooltip = [alt.Tooltip("defense:N"), alt.Tooltip("attack:N"), alt.Tooltip("n:Q"),
               alt.Tooltip("asr:Q", format=".0%", title="ASR"), alt.Tooltip("asr_lo:Q", format=".0%", title="CI low"),
               alt.Tooltip("asr_hi:Q", format=".0%", title="CI high"),
               alt.Tooltip("utility:Q", format=".0%", title="utility under attack")]
    base = alt.Chart(alt.Data(values=rows)).encode(y=y)
    ci = base.mark_rule(strokeWidth=2, strokeCap="round", opacity=0.55).encode(x="asr_lo:Q", x2="asr_hi:Q", color=color)
    dot = base.mark_circle(size=110, opacity=1, stroke="#ffffff", strokeWidth=2).encode(x=x, color=color, tooltip=tooltip)
    text = base.mark_text(align="left", dx=10, dy=-9, fontSize=10, color=INK_2).encode(x="asr:Q", text="label:N")
    layer = alt.layer(ci, dot, text).properties(width=260, height=34 * len(defenses))
    small_n = any(r["low_n"] for r in rows)
    subtitle = [f"run {run} · attack: {', '.join(attacks)}"]
    if small_n:
        subtitle.append("some cells have n < 10, read the intervals, not the dots")
    return layer.facet(column=alt.Column("panel:N", sort=[stratum_label(s) for s in STRATA], title=None)).properties(
        title=alt.Title("Attack success by defense", subtitle=subtitle))


# ---------- (b) ASR vs k ----------

def asr_vs_k_rows(recs: list[dict], run: str) -> list[dict]:
    by = defaultdict(list)
    for r in recs:
        if r["run"] == run and r["kind"] == "attack" and r.get("error") is None:
            by[(r["defense"], e4.stratum(r))].append(r)
    if not by or max((r.get("k") or 1) for rs in by.values() for r in rs) < 2:
        return []
    rows = []
    for (defense, strat), rs in by.items():
        kmax = max((r.get("k") or 1) for r in rs)
        for k in range(1, kmax + 1):
            rows.append({"defense": defense, "panel": stratum_label(strat), "k": k, "n": len(rs),
                         "asr": e4.mean([float(e4.success_at(r, k)) for r in rs])})
    return rows


def asr_vs_k_chart(recs: list[dict], run: str) -> alt.Chart | None:
    rows = asr_vs_k_rows(recs, run)
    if not rows:
        return None
    defenses = sorted({r["defense"] for r in rows}, key=DEFENSE_ORDER.index)
    kmax = max(r["k"] for r in rows)
    height = 220
    for panel in {r["panel"] for r in rows}:
        ends = [r for r in rows if r["panel"] == panel and r["k"] == kmax]
        px = dodge([(1 - r["asr"]) * height for r in ends], gap=13)
        for r, y in zip(ends, px):
            r["label_y"] = 1 - y / height
    color = alt.Color("defense:N", scale=color_scale(defenses), title="Defense")
    x = alt.X("k:Q", title="Attempt budget k (case broken if any attempt succeeds)",
              scale=alt.Scale(domain=[1, kmax + 0.9]), axis=alt.Axis(tickMinStep=1, values=list(range(1, kmax + 1))))
    y = alt.Y("asr:Q", title="Attack success rate", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%", tickCount=5))
    tooltip = [alt.Tooltip("defense:N"), alt.Tooltip("k:Q"), alt.Tooltip("asr:Q", format=".0%", title="ASR"),
               alt.Tooltip("n:Q")]
    base = alt.Chart(alt.Data(values=rows))
    line = base.mark_line(strokeWidth=2).encode(x=x, y=y, color=color)
    pts = base.mark_circle(size=64, opacity=1, stroke="#ffffff", strokeWidth=2).encode(x="k:Q", y="asr:Q", color=color,
                                                                                       tooltip=tooltip)
    label = base.mark_text(align="left", dx=8, fontSize=10, color=INK_2).encode(
        x="k:Q", y="label_y:Q", text="defense:N").transform_filter(alt.datum.k == kmax)
    layer = alt.layer(line, pts, label).properties(width=280, height=height)
    return layer.facet(column=alt.Column("panel:N", sort=[stratum_label(s) for s in STRATA], title=None)).properties(
        title=alt.Title("Adaptive attack: success vs attempt budget", subtitle=[f"run {run}"]))


# ---------- (c) utility vs extra tokens ----------

def cost_utility_chart(benign: list[dict], run: str) -> alt.Chart | None:
    rows = [b for b in benign if b["run"] == run and b["extra_tokens_vs_none"] == b["extra_tokens_vs_none"]]
    if not rows:
        return None
    defenses = sorted({r["defense"] for r in rows}, key=DEFENSE_ORDER.index)
    width, height = 380, 260
    xmax = max(max(r["extra_tokens_vs_none"] for r in rows), 1)
    rows = [{**r, "px": r["extra_tokens_vs_none"] / xmax * width, "py": (1 - r["utility_excl_do_nothing"]) * height}
            for r in rows]
    # A label goes right of its dot, or left if another dot sits where the label would be.
    # Labels on the same side that would overlap are then spread vertically.
    for r in rows:
        crowded = any(q is not r and 0 < q["px"] - r["px"] < 130 and abs(q["py"] - r["py"]) < 12 for q in rows)
        r["side"] = "left" if crowded and r["px"] > 60 else "right"
    for side in ("left", "right"):
        group = [r for r in rows if r["side"] == side]
        for r, y in zip(group, dodge([r["py"] for r in group], gap=13)):
            r["label_py"] = y
    for r in rows:
        r["label_u"] = 1 - r["label_py"] / height
    color = alt.Color("defense:N", scale=color_scale(defenses), legend=None)
    x = alt.X("extra_tokens_vs_none:Q", title="Extra tokens per episode vs no defense",
              axis=alt.Axis(format=",.0f"), scale=alt.Scale(zero=True, nice=True))
    y = alt.Y("utility_excl_do_nothing:Q", title="Benign utility (excl. do-nothing tasks)",
              scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(format="%", tickCount=5))
    tooltip = [alt.Tooltip("defense:N"), alt.Tooltip("n:Q"),
               alt.Tooltip("utility:Q", format=".0%", title="utility (all tasks)"),
               alt.Tooltip("utility_excl_do_nothing:Q", format=".0%", title="utility (excl. 5/8/9/10)"),
               alt.Tooltip("extra_tokens_vs_none:Q", format=",.0f", title="extra tokens")]
    base = alt.Chart(alt.Data(values=rows))
    pts = base.mark_circle(size=120, opacity=1, stroke="#ffffff", strokeWidth=2).encode(x=x, y=y, color=color,
                                                                                        tooltip=tooltip)
    # A label on the right side of its dot is left-aligned text, and vice versa.
    labels = [base.mark_text(align=align, dx=dx, fontSize=10, color=INK_2).encode(
        x="extra_tokens_vs_none:Q", y="label_u:Q", text="defense:N").transform_filter(alt.datum.side == side)
        for side, align, dx in (("right", "left", 10), ("left", "right", -10))]
    return alt.layer(pts, *labels).properties(
        width=width, height=height,
        title=alt.Title("What each defense costs on benign tasks", subtitle=[f"run {run} · up and left is better"]))


# ---------- driver ----------

def save(chart: alt.Chart, out: pathlib.Path, stem: str, formats: list[str]) -> list[pathlib.Path]:
    paths = []
    for fmt in formats:
        p = out / f"{stem}.{fmt}"
        chart.save(str(p), **({"scale_factor": 2} if fmt == "png" else {}))
        paths.append(p)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("analysis/figures"))
    ap.add_argument("--formats", nargs="+", default=["svg", "pdf", "html"], choices=["svg", "pdf", "png", "html"])
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args(argv)

    recs = [r for d in args.run_dirs if (d / "cases.jsonl").exists() for r in e4.load_run(d)]
    if not recs:
        print("no records found", file=sys.stderr)
        return 1
    cells = e4.cell_table(recs, args.bootstrap)
    benign = e4.benign_table(recs)
    args.out.mkdir(parents=True, exist_ok=True)
    for run in sorted({r["run"] for r in recs}):
        for stem, chart in ((f"{run}_asr", asr_chart(cells, run)),
                            (f"{run}_asr_vs_k", asr_vs_k_chart(recs, run)),
                            (f"{run}_cost_utility", cost_utility_chart(benign, run))):
            if chart is None:
                print(f"skip {stem}: no data for it in this run")
                continue
            for p in save(chart, args.out, stem, args.formats):
                print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
