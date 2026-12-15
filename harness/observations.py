"""Aggregate normalized provider observations without collecting session data."""
from collections import Counter, defaultdict
import math


COUNTERS = ("input", "cache_read", "cache_write", "output", "reasoning")
ACTIVITY = {"model-step", "tool", "shell"}


def span_seconds(start, end):
    return (end - start) / 1000 if start is not None and end is not None and start <= end else None


def union_seconds(intervals):
    total = 0
    end = None
    for start, stop in sorted((a, b) for a, b in intervals if span_seconds(a, b) is not None):
        if end is None or stop > end:
            total += stop - (start if end is None else max(start, end))
            end = stop
    return total / 1000


def summarize(events, start_ms, captured_ms):
    """Use event starts in the inclusive window and only finished native spans.

    An event missing its start cannot be attributed to this window. An end
    after capture is unavailable at capture. Counters are provider observations
    from in-window records, including partial records and observed retries.
    """
    if span_seconds(start_ms, captured_ms) is None:
        raise ValueError("invalid observation window")
    activity = [event for event in events if event["kind"] in ACTIVITY]
    rows = [event for event in activity if event["start_ms"] is not None
            and start_ms <= event["start_ms"] <= captured_ms]
    intervals = []
    step_ends = []
    models = defaultdict(lambda: {"steps": 0, "retries": 0, "errors": 0,
                                  "totals": Counter(), "observed": Counter()})
    tools = Counter()
    failed_tools = 0
    for event in rows:
        start, end = event["start_ms"], event["end_ms"]
        kind = event["kind"]
        if span_seconds(start, end) is not None and end <= captured_ms:
            intervals.append((start, end))
            if kind == "model-step":
                step_ends.append(end)
        if kind == "model-step":
            model = models[event.get("model") or "unknown"]
            model["steps"] += 1
            model["retries"] += event.get("retry") is True
            model["errors"] += event.get("provider_error") is True
            for key in COUNTERS:
                value = event.get("tokens", {}).get(key)
                if (type(value) is int or (type(value) is float and math.isfinite(value))) and value >= 0:
                    model["totals"][key] += value
                    model["observed"][key] += 1
        else:
            tools[event.get("tool") or ("shell" if kind == "shell" else "unknown")] += 1
            failed_tools += event.get("status") == "error"
    last_end = max((end for _, end in intervals), default=None)
    last_step_end = max(step_ends, default=None)
    return {
        "captured_ms": captured_ms,
        "last_completed_step_end_ms": last_step_end,
        "last_completed_activity_end_ms": last_end,
        "to_last_completed_activity_s": span_seconds(start_ms, last_end),
        "after_last_completed_activity_to_capture_s": span_seconds(last_end, captured_ms),
        "observed_activity_union_s": union_seconds(intervals) if intervals else None,
        "timed_activity_events": len(intervals),
        "in_window_activity_events": len(rows),
        "activity_events_without_start": sum(event["start_ms"] is None for event in activity),
        "models": {name: {**model, "totals": dict(model["totals"]),
                          "observed": dict(model["observed"])} for name, model in sorted(models.items())},
        "tools": dict(sorted(tools.items())),
        "failed_tools": failed_tools,
    }
