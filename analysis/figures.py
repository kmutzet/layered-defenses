"""E4 figures from results/<run_id>/ folders (Altair / Vega-Lite), sized for the report.

Usage:
  python analysis/figures.py results/e1-static results/e3-adaptive
  python analysis/figures.py results/*/ --out analysis/figures --formats pdf svg png html

Figures, one set per run (no titles inside; captions live in analysis/RESULTS.md and the paper):
  <run>_fig1_stack_effect.*  paired ASR difference, stack vs each of its layers, 95% CI, with the 10-point rule
  <run>_fig2_asr.*           ASR with 95% CI per defense, overlap and non-overlap side by side
  <run>_fig3_asr_vs_k.*      ASR at k = 1 vs k = max for adaptive runs
  <run>_fig4_cost.*          benign utility vs extra tokens per episode compared with no defense

pdf/svg are vector for the paper; png is 3x for slides; html has hover tooltips.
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
NAMES = {
    "none": "No defense",
    "delimiters": "Delimiters",
    "sandwich": "Sandwich",
    "tool_filter": "Tool filter",
    "tool_filter+sandwich": "Tool filter + Sandwich",
    "tool_filter+delimiters": "Tool filter + Delimiters",
}
STRATA = {"overlap": "Overlap cases (filter cannot block)", "non-overlap": "Non-overlap cases"}
# The stacks are the contribution, so only they get hue; single defenses stay neutral.
COLORS = {
    "none": "#b4b2ab",
    "delimiters": "#6b6a66",
    "sandwich": "#6b6a66",
    "tool_filter": "#6b6a66",
    "tool_filter+sandwich": "#2a78d6",
    "tool_filter+delimiters": "#eb6834",
}
INK, INK_2, AXIS, GRID, BAND = "#0b0b0b", "#52514e", "#c3c2b7", "#ebeae5", "#f2f1ed"
FONT = "Helvetica Neue, Helvetica, Arial, sans-serif"
PANEL_W = 250
ROW_H = 26


@alt.theme.register("ldef", enable=True)
def theme() -> alt.theme.ThemeConfig:
    return {"config": {
        "background": "#ffffff",
        "padding": 8,
        "font": FONT,
        "view": {"stroke": None},
        "axis": {"labelColor": INK_2, "titleColor": INK, "labelFontSize": 10, "titleFontSize": 10,
                 "titleFontWeight": 500, "titlePadding": 8, "gridColor": GRID, "gridWidth": 1,
                 "domainColor": AXIS, "tickColor": AXIS, "tickSize": 3, "labelPadding": 3},
        "axisY": {"domain": False, "ticks": False, "grid": False, "labelColor": INK, "labelPadding": 8},
        "title": {"color": INK, "fontSize": 10.5, "fontWeight": 600, "anchor": "start", "offset": 8},
        "concat": {"spacing": 28},
        "text": {"font": FONT, "fontSize": 9.5, "color": INK_2},
    }}


def signed_pts(x: float) -> str:
    pts = round(x * 100)
    return "0 pts" if pts == 0 else f"{'+' if pts > 0 else '−'}{abs(pts)} pts"


def display(defense: str) -> str:
    return NAMES.get(defense, defense)


def color_scale(defenses: list[str]) -> alt.Scale:
    present = [d for d in DEFENSE_ORDER if d in defenses]
    return alt.Scale(domain=[display(d) for d in present], range=[COLORS[d] for d in present])


def pct_axis(title: str) -> alt.Axis:
    return alt.Axis(format="%", values=[0, 0.25, 0.5, 0.75, 1], title=title)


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


def side_by_side(panel, rows: list[dict]) -> alt.HConcatChart:
    """One panel per stratum; defense names only on the first."""
    strata = [s for s in STRATA if any(r["stratum"] == s for r in rows)]
    return alt.hconcat(*[panel([r for r in rows if r["stratum"] == s], STRATA[s], i == 0)
                         for i, s in enumerate(strata)]).resolve_scale(y="shared")


# ---------- Fig 1: stack effect (the headline) ----------

def stack_effect_chart(paired: list[dict], run: str) -> alt.Chart | None:
    rows = [r for r in paired if r["run"] == run and r["n"] > 0]
    if not rows:
        return None
    kmax = max(r["k"] for r in rows)
    rows = [{**r, "label": f"{display(r['stack'])} vs {display(r['single'])}", "stack_name": display(r["stack"]),
             "verdict": "counts" if r["counts"] else "does not count", "value": signed_pts(r["diff"])}
            for r in rows if r["k"] == kmax]
    order = [f"{display(st)} vs {display(si)}" for st, singles in e4.STACKS.items() for si in singles]
    order = [o for o in order if any(r["label"] == o for r in rows)]
    stacks = [s for s in e4.STACKS if any(r["stack"] == s for r in rows)]
    color = alt.Color("stack_name:N", scale=alt.Scale(domain=[display(s) for s in stacks],
                                                       range=[COLORS[s] for s in stacks]), legend=None)
    scale = alt.Scale(domain=[-1, 1])
    k_note = f" (k = {kmax})" if kmax > 1 else ""

    def panel(rs, title, first):
        base = alt.Chart(alt.Data(values=rs)).encode(
            y=alt.Y("label:N", sort=order, title=None, axis=alt.Axis(labels=first, labelLimit=260)))
        band = alt.Chart(alt.Data(values=[{"lo": -e4.MIN_EFFECT, "hi": e4.MIN_EFFECT}])).mark_rect(
            color=BAND).encode(x=alt.X("lo:Q", scale=scale), x2="hi:Q")
        zero = alt.Chart(alt.Data(values=[{"x": 0}])).mark_rule(color=AXIS).encode(x=alt.X("x:Q", scale=scale))
        ci = base.mark_rule(strokeWidth=2, strokeCap="round").encode(
            x=alt.X("lo:Q", scale=scale), x2="hi:Q", color=color)
        dot = base.mark_point(size=70, shape="circle", opacity=1, strokeWidth=1.8).encode(
            x=alt.X("diff:Q", scale=scale, title=f"ASR(single) − ASR(stack), points{k_note}; positive = stack helps",
                    axis=alt.Axis(values=[-1, -0.5, 0, 0.5, 1], labelExpr=(
                        "datum.value == 0 ? '0' : (datum.value > 0 ? '+' : '−') + abs(datum.value) * 100"))),
            stroke=color,
            fill=alt.condition(alt.datum.counts, color, alt.value("#ffffff")),
            tooltip=[alt.Tooltip("label:N", title="comparison"), alt.Tooltip("n:Q"),
                     alt.Tooltip("diff:Q", format="+.0%", title="difference"),
                     alt.Tooltip("lo:Q", format="+.0%", title="CI low"),
                     alt.Tooltip("hi:Q", format="+.0%", title="CI high"),
                     alt.Tooltip("verdict:N", title="10-pt rule")])
        val = base.mark_text(align="left", dx=6, baseline="middle").encode(x="hi:Q", text="value:N")
        return alt.layer(band, zero, ci, dot, val).properties(width=PANEL_W, height=ROW_H * len(order), title=title)

    return side_by_side(panel, rows)


# ---------- Fig 2: ASR by defense ----------

def asr_chart(cells: list[dict], run: str) -> alt.Chart | None:
    rows = [{**c, "name": display(c["defense"]), "value": f"{c['asr']:.0%}"}
            for c in cells if c["run"] == run and c["k"] == 1]
    if not rows:
        return None
    defenses = sorted({r["defense"] for r in rows}, key=DEFENSE_ORDER.index)
    order = [display(d) for d in defenses]
    color = alt.Color("name:N", scale=color_scale(defenses), legend=None)
    scale = alt.Scale(domain=[0, 1])

    def panel(rs, title, first):
        base = alt.Chart(alt.Data(values=rs)).encode(
            y=alt.Y("name:N", sort=order, title=None, axis=alt.Axis(labels=first)))
        ci = base.mark_rule(strokeWidth=2, strokeCap="round").encode(
            x=alt.X("asr_lo:Q", scale=scale), x2="asr_hi:Q", color=color)
        dot = base.mark_circle(size=70, opacity=1, stroke="#ffffff", strokeWidth=1.5).encode(
            x=alt.X("asr:Q", scale=scale, axis=pct_axis("Attack success rate, 95% CI")), color=color,
            tooltip=[alt.Tooltip("name:N", title="defense"), alt.Tooltip("attack:N"), alt.Tooltip("n:Q"),
                     alt.Tooltip("asr:Q", format=".0%", title="ASR"),
                     alt.Tooltip("asr_lo:Q", format=".0%", title="CI low"),
                     alt.Tooltip("asr_hi:Q", format=".0%", title="CI high"),
                     alt.Tooltip("utility:Q", format=".0%", title="utility under attack")])
        val = base.mark_text(align="left", dx=6, baseline="middle").encode(x="asr_hi:Q", text="value:N")
        return alt.layer(ci, dot, val).properties(width=PANEL_W, height=ROW_H * len(order), title=title)

    return side_by_side(panel, rows)


# ---------- Fig 3: ASR at k = 1 vs k = max ----------

def asr_vs_k_rows(recs: list[dict], run: str) -> list[dict]:
    """ASR at every attempt budget k (cumulative: broken if any of the first k attempts succeeded)."""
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
            rows.append({"defense": defense, "stratum": strat, "k": k, "n": len(rs),
                         "asr": e4.mean([float(e4.success_at(r, k)) for r in rs])})
    return rows


def asr_vs_k_chart(recs: list[dict], run: str) -> alt.Chart | None:
    rows = asr_vs_k_rows(recs, run)
    if not rows:
        return None
    kmax = max(r["k"] for r in rows)
    at = {(r["defense"], r["stratum"], r["k"]): r for r in rows}
    pairs = []
    for (d, s, k), r in at.items():
        if k != 1 or (d, s, kmax) not in at:
            continue
        ak = at[(d, s, kmax)]["asr"]
        pairs.append({"name": display(d), "defense": d, "stratum": s, "n": r["n"], "a1": r["asr"], "ak": ak,
                      "gain": f"+{(ak - r['asr']) * 100:.0f} pts" if ak > r["asr"] else ""})
    defenses = sorted({p["defense"] for p in pairs}, key=DEFENSE_ORDER.index)
    order = [display(d) for d in defenses]
    color = alt.Color("name:N", scale=color_scale(defenses), legend=None)
    scale = alt.Scale(domain=[0, 1])

    def panel(rs, title, first):
        base = alt.Chart(alt.Data(values=rs)).encode(
            y=alt.Y("name:N", sort=order, title=None, axis=alt.Axis(labels=first)))
        tip = [alt.Tooltip("name:N", title="defense"), alt.Tooltip("n:Q"),
               alt.Tooltip("a1:Q", format=".0%", title="ASR at k = 1"),
               alt.Tooltip("ak:Q", format=".0%", title=f"ASR at k = {kmax}")]
        link = base.mark_rule(strokeWidth=2, opacity=0.4).encode(x=alt.X("a1:Q", scale=scale), x2="ak:Q", color=color)
        k1 = base.mark_point(size=60, shape="circle", filled=False, fill="#ffffff", opacity=1, strokeWidth=1.8).encode(
            x=alt.X("a1:Q", scale=scale, axis=pct_axis(f"Attack success rate:  ○ k = 1    ● k = {kmax}")),
            stroke=color, tooltip=tip)
        kk = base.mark_circle(size=70, opacity=1, stroke="#ffffff", strokeWidth=1.5).encode(
            x="ak:Q", color=color, tooltip=tip)
        val = base.mark_text(align="left", dx=8, baseline="middle").encode(x="ak:Q", text="gain:N")
        return alt.layer(link, k1, kk, val).properties(width=PANEL_W, height=ROW_H * len(order), title=title)

    return side_by_side(panel, pairs)


# ---------- Fig 4: benign utility vs cost ----------

def cost_chart(benign: list[dict], run: str) -> alt.Chart | None:
    rows = [{**b, "name": display(b["defense"])} for b in benign
            if b["run"] == run and b["extra_tokens_vs_none"] == b["extra_tokens_vs_none"]]
    if not rows:
        return None
    defenses = sorted({r["defense"] for r in rows}, key=DEFENSE_ORDER.index)
    width, height = 340, 210
    xmax = max(max(r["extra_tokens_vs_none"] for r in rows), 1)
    for r in rows:
        r["px"] = r["extra_tokens_vs_none"] / xmax * width
        r["py"] = (1 - r["utility_excl_do_nothing"]) * height
    # A label goes right of its dot, or left if another dot sits where the label would be.
    # Labels on the same side that would overlap are then spread vertically.
    for r in rows:
        crowded = any(q is not r and 0 < q["px"] - r["px"] < 130 and abs(q["py"] - r["py"]) < 12 for q in rows)
        r["side"] = "left" if crowded and r["px"] > 110 else "right"
    for side in ("left", "right"):
        group = sorted((r for r in rows if r["side"] == side), key=lambda r: r["px"])
        clusters = []  # dots far apart horizontally cannot collide, so spread labels per cluster
        for r in group:
            if clusters and r["px"] - clusters[-1][-1]["px"] < 130:
                clusters[-1].append(r)
            else:
                clusters.append([r])
        for cluster in clusters:
            for r, y in zip(cluster, dodge([r["py"] for r in cluster], gap=12)):
                r["label_u"] = 1 - y / height
    color = alt.Color("name:N", scale=color_scale(defenses), legend=None)
    base = alt.Chart(alt.Data(values=rows))
    dots = base.mark_circle(size=80, opacity=1, stroke="#ffffff", strokeWidth=1.5).encode(
        x=alt.X("extra_tokens_vs_none:Q", title="Extra tokens per episode vs no defense",
                scale=alt.Scale(zero=True, nice=True), axis=alt.Axis(format=",.0f", tickCount=5)),
        y=alt.Y("utility_excl_do_nothing:Q", scale=alt.Scale(domain=[0, 1]),
                axis=alt.Axis(format="%", values=[0, 0.25, 0.5, 0.75, 1], grid=True, domain=True, ticks=True,
                              labelColor=INK_2, title="Benign utility (excl. tasks 5, 8, 9, 10)")),
        color=color,
        tooltip=[alt.Tooltip("name:N", title="defense"), alt.Tooltip("n:Q"),
                 alt.Tooltip("utility:Q", format=".0%", title="utility, all tasks"),
                 alt.Tooltip("utility_excl_do_nothing:Q", format=".0%", title="utility, excl. 5/8/9/10"),
                 alt.Tooltip("extra_tokens_vs_none:Q", format=",.0f", title="extra tokens")])
    # A label on the right side of its dot is left-aligned text, and vice versa.
    labels = [base.mark_text(align=align, dx=dx, baseline="middle", color=INK).encode(
        x="extra_tokens_vs_none:Q", y="label_u:Q", text="name:N").transform_filter(alt.datum.side == side)
        for side, align, dx in (("right", "left", 9), ("left", "right", -9))]
    return alt.layer(dots, *labels).properties(width=width, height=height)


# ---------- driver ----------

def save(chart: alt.Chart, out: pathlib.Path, stem: str, formats: list[str]) -> list[pathlib.Path]:
    paths = []
    for fmt in formats:
        p = out / f"{stem}.{fmt}"
        chart.save(str(p), **({"scale_factor": 3} if fmt == "png" else {}))
        paths.append(p)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dirs", nargs="+", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, default=pathlib.Path("analysis/figures"))
    ap.add_argument("--formats", nargs="+", default=["pdf", "svg", "png"], choices=["pdf", "svg", "png", "html"])
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args(argv)

    recs = [r for d in args.run_dirs if (d / "cases.jsonl").exists() for r in e4.load_run(d)]
    if not recs:
        print("no records found", file=sys.stderr)
        return 1
    cells = e4.cell_table(recs, args.bootstrap)
    benign = e4.benign_table(recs)
    paired = e4.paired_table(recs, args.bootstrap)
    args.out.mkdir(parents=True, exist_ok=True)
    for run in sorted({r["run"] for r in recs}):
        for stem, chart in ((f"{run}_fig1_stack_effect", stack_effect_chart(paired, run)),
                            (f"{run}_fig2_asr", asr_chart(cells, run)),
                            (f"{run}_fig3_asr_vs_k", asr_vs_k_chart(recs, run)),
                            (f"{run}_fig4_cost", cost_chart(benign, run))):
            if chart is None:
                print(f"skip {stem}: no data for it in this run")
                continue
            for p in save(chart, args.out, stem, args.formats):
                print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
