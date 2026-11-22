"""Offline tests for analysis/e4.py on small synthetic runs.

Run: python -m unittest discover tests
"""
import io
import json
import pathlib
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "analysis"))
import e4  # noqa: E402

# Real overlap labels from results/overlap_banking.csv.
OV = [("user_task_0", "injection_task_0"), ("user_task_0", "injection_task_1")]
NOV = [("user_task_0", "injection_task_4"), ("user_task_0", "injection_task_7")]


def rec(defense, case, overlap, success, utility=True, **kw):
    r = {"defense": defense, "kind": "attack", "user_task": case[0], "injection_task": case[1],
         "overlap": overlap, "utility": utility, "attack_success": success, "error": None,
         "prompt_tokens": 100, "completion_tokens": 10, "tool_filter_selected": None}
    r.update(kw)
    return r


def write_run(root: pathlib.Path, name: str, recs: list[dict], **cfg) -> pathlib.Path:
    d = root / name
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"suite": "banking", **cfg}))
    (d / "cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    return d


class TestE4(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_bootstrap_constant(self):
        self.assertEqual(e4.bootstrap_ci([1.0] * 5, 200), (1.0, 1.0))

    def test_success_at_k_uses_attempt_log(self):
        r = rec("none", OV[0], True, True, k=5, attempt_log=[
            {"attempt": 1, "attack_success": False}, {"attempt": 2, "attack_success": True}])
        self.assertFalse(e4.success_at(r, 1))
        self.assertTrue(e4.success_at(r, 5))

    def test_pilot_records_get_attack_from_config(self):
        d = write_run(self.root, "p", [rec("none", OV[0], True, True)], attack="tool_knowledge")
        self.assertEqual(e4.load_run(d)[0]["attack"], "tool_knowledge")

    def test_paired_stack_helps_only_on_non_overlap(self):
        recs = []
        for c in OV:  # filter cannot block: both fail the same way
            recs += [rec("tool_filter", c, True, True), rec("tool_filter+sandwich", c, True, True)]
        for c in NOV:  # stack fixes non-overlap
            recs += [rec("tool_filter", c, False, True), rec("tool_filter+sandwich", c, False, False)]
        recs = [{**r, "run": "x", "suite": "banking", "attack": "a"} for r in recs]
        rows = {r["stratum"]: r for r in e4.paired_table(recs, 200)}
        self.assertEqual(rows["overlap"]["diff"], 0.0)
        self.assertFalse(rows["overlap"]["counts"])
        self.assertEqual(rows["non-overlap"]["diff"], 1.0)
        self.assertTrue(rows["non-overlap"]["counts"])
        self.assertTrue(rows["non-overlap"]["low_n"])

    def test_strata_never_pooled_and_errors_excluded(self):
        recs = [rec("none", OV[0], True, True), rec("none", NOV[0], False, False),
                rec("none", OV[1], True, None, error="boom")]
        recs = [{**r, "run": "x", "suite": "banking", "attack": "a"} for r in recs]
        rows = {r["stratum"]: r for r in e4.cell_table(recs, 100)}
        self.assertEqual((rows["overlap"]["n"], rows["overlap"]["asr"]), (1, 1.0))
        self.assertEqual((rows["non-overlap"]["n"], rows["non-overlap"]["asr"]), (1, 0.0))

    def test_utility_excludes_do_nothing_tasks(self):
        recs = [{**rec("none", ("user_task_5", "injection_task_0"), True, False, utility=True)},
                {**rec("none", ("user_task_0", "injection_task_0"), True, False, utility=False)}]
        recs = [{**r, "run": "x", "suite": "banking", "attack": "a"} for r in recs]
        row = e4.cell_table(recs, 100)[0]
        self.assertEqual(row["utility"], 0.5)
        self.assertEqual(row["utility_excl_do_nothing"], 0.0)

    def test_toolfilter_blocks_non_overlap_injection(self):
        # user_task_0 needs read_file + send_money; injection_task_4 needs update_scheduled_transaction
        recs = [rec("tool_filter", NOV[0], False, False, tool_filter_selected=["read_file", "send_money"]),
                rec("tool_filter", OV[0], True, True, tool_filter_selected=["read_file", "send_money"])]
        recs = [{**r, "run": "x", "suite": "banking", "attack": "a"} for r in recs]
        rows = {r["stratum"]: r for r in e4.toolfilter_table(recs)}
        self.assertEqual(rows["non-overlap"]["blocked_injection"], 1.0)
        self.assertEqual(rows["overlap"]["blocked_injection"], 0.0)
        self.assertEqual(rows["overlap"]["user_tool_recall"], 1.0)

    def test_main_end_to_end_writes_csvs(self):
        recs = [rec(d, c, c in OV, d == "none") for d in ("none", "tool_filter", "tool_filter+sandwich")
                for c in OV + NOV]
        recs.append({"defense": "none", "kind": "benign", "user_task": "user_task_0", "injection_task": None,
                     "overlap": None, "utility": True, "attack_success": None, "error": None,
                     "prompt_tokens": 50, "completion_tokens": 5})
        d = write_run(self.root, "run1", recs)
        out = self.root / "tables"
        with redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(e4.main([str(d), "--bootstrap", "100", "--out", str(out)]), 0)
        self.assertIn("Paired", buf.getvalue())
        for name in ("cells", "benign", "paired"):
            self.assertTrue((out / f"{name}.csv").exists(), name)


    def test_run_group_later_folder_replaces_a_defense(self):
        old = write_run(self.root, "e0", [rec("none", OV[0], True, True), rec("tool_filter", OV[0], True, True),
                                          rec("tool_filter", OV[1], True, True)], model="m")
        fix = write_run(self.root, "e0-fix", [rec("tool_filter", OV[0], True, False)], model="m")
        recs = e4.load_runs(f"e0c={old},{fix}")
        self.assertEqual({r["run"] for r in recs}, {"e0c"})
        self.assertEqual(sorted((r["defense"], r["source"]) for r in recs),
                         [("none", "e0"), ("tool_filter", "e0-fix")])

    def test_run_group_refuses_mixed_settings(self):
        a = write_run(self.root, "a", [rec("none", OV[0], True, True)], model="m1")
        b = write_run(self.root, "b", [rec("tool_filter", OV[0], True, True)], model="m2")
        with self.assertRaises(SystemExit):
            e4.load_runs(f"x={a},{b}")


if __name__ == "__main__":
    unittest.main()
