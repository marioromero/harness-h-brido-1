import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from harness.__main__ import main
from harness.observations import summarize


def event(kind, start, end, **fields):
    return dict(kind=kind, start_ms=start, end_ms=end, **fields)


class Observations(unittest.TestCase):
    def test_capture_delay_only_moves_capture_fields(self):
        rows = [event("model-step", 1100, 3000, model="test/model",
                      tokens={"input": 70, "cache_read": 30})]
        at_end = summarize(rows, 1000, 3000)
        delayed = summarize(rows, 1000, 63000)
        self.assertEqual(at_end["to_last_completed_activity_s"], 2)
        self.assertEqual(at_end["observed_activity_union_s"], 1.9)
        self.assertEqual(at_end["after_last_completed_activity_to_capture_s"], 0)
        self.assertEqual(delayed.pop("after_last_completed_activity_to_capture_s"), 60)
        at_end.pop("after_last_completed_activity_to_capture_s")
        self.assertEqual(delayed.pop("captured_ms"), 63000)
        at_end.pop("captured_ms")
        self.assertEqual(delayed, at_end)

    def test_child_overlap_retries_partial_counters_and_tools(self):
        rows = [
            event("model-step", 1000, 4000, model="a", tokens={"input": 10, "output": 8, "reasoning": 3}),
            event("model-step", 2000, 3500, model="b", tokens={"input": 5, "cache_read": 0}),
            event("model-step", 4000, 4050, model="a", retry=True, provider_error=True, tokens={"cache_write": 4}),
            event("model-step", 4100, None, model="a", tokens={"input": 2, "output": True}),
            event("tool", 1800, 2900, tool="read"),
            event("tool", 5000, 5500, tool="edit", status="error"),
            event("shell", 5600, 7000),
            event("tool", None, 5800, tool="read"),
            event("tool", 6001, 6100, tool="read"),
        ]
        result = summarize(rows, 1000, 6000)
        self.assertEqual(result["observed_activity_union_s"], 3.55)
        self.assertEqual(result["last_completed_step_end_ms"], 4050)
        self.assertEqual(result["last_completed_activity_end_ms"], 5500)
        self.assertEqual(result["after_last_completed_activity_to_capture_s"], 0.5)
        self.assertEqual(result["timed_activity_events"], 5)
        self.assertEqual(result["in_window_activity_events"], 7)
        self.assertEqual(result["activity_events_without_start"], 1)
        self.assertEqual(result["tools"], {"edit": 1, "read": 1, "shell": 1})
        self.assertEqual(result["failed_tools"], 1)
        self.assertEqual(result["models"]["a"], {
            "steps": 3, "retries": 1, "errors": 1,
            "totals": {"input": 12, "output": 8, "reasoning": 3, "cache_write": 4},
            "observed": {"input": 2, "output": 1, "reasoning": 1, "cache_write": 1},
        })
        self.assertEqual(result["models"]["b"]["totals"], {"input": 5, "cache_read": 0})

    def test_no_complete_span_stays_unknown(self):
        result = summarize([event("model-step", 1, 0), event("tool", 3, None)], 1, 3)
        self.assertIsNone(result["observed_activity_union_s"])
        self.assertIsNone(result["after_last_completed_activity_to_capture_s"])
        self.assertIsNone(result["last_completed_step_end_ms"])
        self.assertEqual(result["models"]["unknown"]["observed"], {})

    def test_compaction_counters_are_separate_from_steps_and_activity(self):
        rows = [event("model-step", 1, 2, model="test/model", tokens={"input": 182}),
                event("compaction", 3, None, tokens={"input": 570, "cache_read": 5632, "reasoning": 0}),
                event("compaction", 4, None), event("compaction", 6, None, tokens={"input": 999})]
        result = summarize(iter(rows), 0, 5)
        self.assertEqual(result["compaction"], {"markers": 2,
            "totals": {"input": 570, "cache_read": 5632, "reasoning": 0},
            "observed": {"input": 1, "cache_read": 1, "reasoning": 1}})
        self.assertEqual(result["models"]["test/model"]["totals"], {"input": 182})
        self.assertEqual(result["last_completed_activity_end_ms"], 2)
        self.assertEqual(result["in_window_activity_events"], 1)

    def test_cli_reads_local_observation_without_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = dict(events=[event("tool", 10, 30, tool="read")], start_ms=0, captured_ms=40)
            obs = root / "obs.json"
            obs.write_text(json.dumps(data), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["audit", "summarize", "--observation", "obs.json"], root), 0)
            self.assertEqual(json.loads(out.getvalue()), summarize(data["events"], 0, 40))
            self.assertEqual(list(root.iterdir()), [obs])

    def test_optional_phase_intervals_do_not_charge_waiting_or_repeat_nested_time(self):
        rows = [
            event("span", 1200, 2200, segment="prepare"),
            event("span", 2200, 3500, segment="edit"),
            event("span", 2400, 3100, segment="subagent"),
            event("span", 3500, 5100, segment="ci-wait"),
            event("span", 3600, 5200, segment="ci-wait"),
            event("span", 4200, 6200, segment="human-wait"),
            event("span", 4100, None, segment="review"),
            event("span", 1000, 4000, segment="private words"),
            event("tool", 2200, 2400, context_chars=dict(delivered=70, reread=20, retained=0)),
            event("tool", 2400, 2700, context_chars=dict(delivered=10, reread=-1, retained=True)),
        ]
        summary = summarize(rows, 1000, 6000)
        self.assertEqual(summary["to_first_edit_s"], 1.2)
        self.assertEqual(summary["segments"]["ci-wait"], {"observed": 2, "union_s": 1.7})
        self.assertEqual(summary["segment_union_s"], 4)
        self.assertEqual(summary["observed_activity_union_s"], 0.5)
        for missing in ("private words", "human-wait", "review"):
            self.assertNotIn(missing, summary["segments"])
        self.assertEqual(summary["context_chars"]["totals"], dict(delivered=80, reread=20, retained=0))
        self.assertEqual(summary["context_chars"]["observed"], dict(delivered=2, reread=1, retained=1))
        self.assertNotIn("context_chars", summarize([], 0, 20))
        self.assertNotIn("segments", summarize([], 0, 20))

    def test_incomplete_edit_has_a_start_without_a_duration(self):
        rows = [event("span", 50, None, segment="edit"), event("span", 10, 15, segment="edit")]
        result = summarize(rows, 20, 80)
        self.assertEqual(result["to_first_edit_s"], 0.03)
        self.assertNotIn("segments", result)
        self.assertIsNone(result["observed_activity_union_s"])
