"""Aggregate normalized provider observations without collecting session data."""
from collections import Counter, defaultdict
import math


COUNTERS = ("input", "cache_read", "cache_write", "output", "reasoning")
ACTIVITY = {"model-step", "tool", "shell"}


def add_counters(target, event):
    for key in COUNTERS:
        value = event.get("tokens", {}).get(key)
        if (type(value) is int or (type(value) is float and math.isfinite(value))) and value >= 0:
            target["totals"][key] += value
            target["observed"][key] += 1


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
    intervals = []
    step_ends = []
    models = defaultdict(lambda: {"steps": 0, "retries": 0, "errors": 0,
                                  "totals": Counter(), "observed": Counter()})
    tools = Counter()
    failed_tools = 0
    activity_count = 0
    missing_start = 0
    compaction = {"markers": 0, "totals": Counter(), "observed": Counter()}
    for event in events:
        kind = event["kind"]
        if kind not in ACTIVITY and kind != "compaction":
            continue
        start = event["start_ms"]
        if start is None:
            missing_start += kind in ACTIVITY
            continue
        if not start_ms <= start <= captured_ms:
            continue
        if kind == "compaction":
            compaction["markers"] += 1
            add_counters(compaction, event)
            continue
        activity_count += 1
        end = event["end_ms"]
        if span_seconds(start, end) is not None and end <= captured_ms:
            intervals.append((start, end))
            if kind == "model-step":
                step_ends.append(end)
        if kind == "model-step":
            model = models[event.get("model") or "unknown"]
            model["steps"] += 1
            model["retries"] += event.get("retry") is True
            model["errors"] += event.get("provider_error") is True
            add_counters(model, event)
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
        "in_window_activity_events": activity_count,
        "activity_events_without_start": missing_start,
        "models": {name: {**model, "totals": dict(model["totals"]),
                          "observed": dict(model["observed"])} for name, model in sorted(models.items())},
        "tools": dict(sorted(tools.items())),
        "failed_tools": failed_tools,
        "compaction": {"markers": compaction["markers"], "totals": dict(compaction["totals"]),
                       "observed": dict(compaction["observed"])},
    }
