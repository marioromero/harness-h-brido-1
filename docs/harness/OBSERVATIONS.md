# Optional session measurements

Keep `audit cold|warm` and milestone markers for local stopwatch measurements. For an experiment with provider telemetry, adapt it outside the normal workflow and run `python -m harness audit summarize --observation PATH` on a normalized JSON file. The command reads local data only and returns a summary. Use a local ignored path such as `.harness/.run/observation.json`.

The input contains `start_ms`, `captured_ms` and `events`. Each normalized event has `kind` (`model-step`, `tool` or `shell`), `start_ms` and `end_ms` in integer milliseconds on the same clock, or `null` for an unavailable timestamp. Include one row per distinct native event across the relevant sessions. Optional fields are `model`, `tokens` (`input`, `cache_read`, `cache_write`, `output`, `reasoning`), `retry`, `provider_error`, `tool` and `status`. Use provider model labels and known tool names. Omit raw prompts, shell arguments, transcript parts, personal data and absolute paths. Parsing provider exports belongs to the adapter.

The summary covers records that started in the window. It reports the last observed completed model step, the last completed activity, time from that completion to capture, and the union of fully observed activity spans. Parent and child intervals may overlap. Missing or unfinished spans give partial coverage. Time after the last recorded completion may include work the provider has yet to export. Tool counts include failed and unfinished calls observed in-window. They may omit nested calls hidden by the runtime.

Token totals are the sum of available counters by model, including observed retries and partial steps. Each counter has an observation count and is omitted when absent. Compare that count with the model's step count. Keep reasoning separate because some providers include it in output. A per-step provider context sample belongs in a separate series. Neither these totals nor a cache counter establish window occupancy or price.

An optional `compaction` event has a marker timestamp in `start_ms` and may carry the same `tokens` fields. The summary reports marker count, counter totals and coverage separately from ordinary steps. One marker gives no duration. Measure request-to-completion wall time separately when the runtime exposes a verified completion.

## Optional comparison across deliveries

An adapter can add observations with `kind` set to `span` and `segment` set to `prepare`, `edit`, `check`, `publish`, `ci-wait`, `review`, `human-wait` or `subagent`. Use the same clock and verified start/end events. A first edit starts at the first observed source modification. Report waiting only from explicit evidence. A gap between comments cannot identify its cause. Each segment reports count and union of completed intervals. Use `segment_union_s` for their combined coverage. Never add overlapping windows or count these labels as model activity.

On the corresponding tool, shell or model event the adapter may attach `context_chars` with measured Unicode counts for delivered text (`delivered`), duplicate portions delivered again (`reread`) and content verifiably reused without fetching (`retained`). Attribute each transfer once. Reuse counts per operation measure avoided retrieval volume, not resident window size. Omit unavailable values. Each counter has its own sample count. Do not send paths, prompts or raw sessions.

For a pilot compare at least three similar deliveries by version and revision, risk, work type, environment and accepted outcome. Track retries, failures, ineffective resumptions, review cycles, regressions and missing observations alongside median and spread. Separate net fixes from inherited changes. Do not infer performance trends from a small pilot.
