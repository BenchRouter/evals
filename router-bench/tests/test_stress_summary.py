import unittest

from runner.stress_summary import summarize, to_markdown, wilson


def rec(i, passed, model="m/a", reason="ok", out="42", status="ok"):
    return {"task_id": "t", "complexity_level": 1, "complexity_tier": "T1", "route_id": "ns/t", "run_index": i,
            "variant_id": f"v{i % 5 + 1}", "status": status, "passed": passed, "score": 1.0 if passed else 0.0,
            "reason_code": reason, "reason": reason, "answer_key": out, "final_answer": out, "served_model": model,
            "latency_s": 1.0, "output_head": out, "ts": "2026-09-25T20:00:00+00:00"}


class StressSummaryTest(unittest.TestCase):
    def test_wilson_bounds_used_in_docs(self):
        self.assertAlmostEqual(wilson(30, 30)[0], 0.886, places=3)

    def test_failures_attributed_to_served_model(self):
        rows = [rec(i, True, model="m/a" if i % 2 else "m/b") for i in range(28)]
        rows.append(rec(28, False, model="m/b", reason="wrong_answer", out="The answer | is 41 " + "x" * 400))
        rows.append(rec(29, False, model="m/b", reason="prose_wrapped_json", out="Sure! {\"a\": 1}"))
        rows.append(rec(30, False, reason="transport_error", status="transport_error"))  # excluded from n
        t = summarize(rows)["tasks"][0]
        self.assertEqual((t["model_runs"], t["passed"]), (30, 28))
        self.assertEqual(t["disqualified_models"], ["m/b"])
        self.assertEqual(t["served_model_failures"], {"m/a": 0, "m/b": 2})
        self.assertEqual([f["reason_code"] for f in t["failures"]], ["wrong_answer", "prose_wrapped_json"])
        self.assertLessEqual(len(t["failures"][0]["excerpt"]), 160)
        self.assertEqual(t["errors"], {"transport_error": 1})
        md = to_markdown(summarize(rows), "x")
        self.assertIn("disqualified: m/b (2 fail)", md)
        self.assertIn("The answer \\| is 41", md)

    def test_clean_run_has_no_disqualifications(self):
        t = summarize([rec(i, True) for i in range(30)])["tasks"][0]
        self.assertEqual((t["passed"], t["failures"], t["disqualified_models"]), (30, [], []))


if __name__ == "__main__":
    unittest.main()
