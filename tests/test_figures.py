"""Offline tests for analysis/figures.py (skipped if altair is not installed).

Run: python -m unittest discover tests
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "analysis"))
HAS_ALTAIR = importlib.util.find_spec("altair") is not None
if HAS_ALTAIR:
    import figures  # noqa: E402

from test_e4 import NOV, OV, rec, write_run  # noqa: E402


def adaptive(defense, case, overlap, first_success_at):
    """A k = 5 record whose attack first succeeds at attempt first_success_at (None = never)."""
    n = first_success_at or 5
    log = [{"attempt": a, "attack_success": a == first_success_at} for a in range(1, n + 1)]
    return rec(defense, case, overlap, first_success_at is not None, k=5, attempt_log=log)


@unittest.skipUnless(HAS_ALTAIR, "altair not installed")
class TestFigures(unittest.TestCase):
    def test_dodge_keeps_order_and_gap(self):
        ys = [50.0, 50.0, 52.0, 200.0]
        out = figures.dodge(ys, gap=13)
        self.assertEqual(out[3], 200.0)  # far label untouched
        crowded = sorted(out[:3])
        self.assertTrue(all(b - a >= 13 - 1e-9 for a, b in zip(crowded, crowded[1:])))
        self.assertAlmostEqual(sum(out[:3]) / 3, sum(ys[:3]) / 3)  # group stays centred

    def test_asr_vs_k_is_cumulative(self):
        recs = [adaptive("tool_filter", OV[0], True, 1), adaptive("tool_filter", OV[1], True, 3)]
        recs = [{**r, "run": "x", "suite": "banking", "attack": "a"} for r in recs]
        by_k = {r["k"]: r["asr"] for r in figures.asr_vs_k_rows(recs, "x")}
        self.assertEqual([by_k[k] for k in range(1, 6)], [0.5, 0.5, 1.0, 1.0, 1.0])

    def test_static_run_has_no_k_figure(self):
        recs = [{**rec("none", OV[0], True, True), "run": "x", "suite": "banking", "attack": "a"}]
        self.assertIsNone(figures.asr_vs_k_chart(recs, "x"))

    def test_main_writes_all_four_figures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            recs = [adaptive(d, c, c in OV, 2 if d == "none" else None)
                    for d in ("none", "tool_filter", "tool_filter+sandwich") for c in OV + NOV]
            recs += [{"defense": d, "kind": "benign", "user_task": "user_task_0", "injection_task": None,
                      "overlap": None, "utility": True, "attack_success": None, "error": None,
                      "prompt_tokens": t, "completion_tokens": 0}
                     for d, t in (("none", 100), ("tool_filter", 150), ("tool_filter+sandwich", 300))]
            d = write_run(root, "run1", recs)
            out = root / "figs"
            self.assertEqual(figures.main([str(d), "--out", str(out), "--formats", "html", "--bootstrap", "50"]), 0)
            for stem in ("fig1_stack_effect", "fig2_asr", "fig3_asr_vs_k", "fig4_cost"):
                self.assertTrue((out / f"run1_{stem}.html").exists(), stem)


if __name__ == "__main__":
    unittest.main()
