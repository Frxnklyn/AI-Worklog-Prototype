# CLI contract for a future VS Code extension

Version 3 prototype. Python 3.9+. No local server needed. Invoke scripts directly via an argument array (Node `spawn`/`execFile`, `shell:false`), not through interpolated shell strings. Use the same Python executable that registered the hook (see `status.cmd`), set `PYTHONUTF8=1`, inherit the environment. Program location and data location are separate; optional `AI_WORKLOG_DATA` overrides the latter for development/tests. In production all consumers must use the same data directory. Paths are absolute or resolved by the scripts.

## Commands

`python scripts/worklog.py task list` -> JSON array of task records, fields as in tasks.csv.

`python scripts/worklog.py task status` -> JSON object `{"active":null,"tasks":3}` or `active` with `interval_id`, `task_id`, `start` (Unix seconds), `activity_type`, `description`.

`python scripts/worklog.py task create ID --title TITLE [--project PROJECT] [--description TEXT] [--parent ID] [--booking-text TEXT] [--booking-task VALUE]` -> JSON task; creates the task or fills missing metadata without overwriting an existing descriptive title. The optional booking flags set or update the per-task `booking_text` and `booking_task` fields; omitted flags leave existing values unchanged, and an explicit empty value clears the corresponding field. Legacy tasks return empty strings for missing booking fields. The HTML report shows both in the task registry.

`python scripts/worklog.py task start|switch|resume ID [--kind KIND] [--description TEXT] [--title TITLE] [--project PROJECT]` -> JSON with `active`. Same task/kind already active is idempotent. Switch closes current timer, starts a new one; start/resume refuses a different active timer. One manual timer globally.

`python scripts/worklog.py task pause|complete [ID]` -> JSON task. Without ID uses active task; explicit ID can update an inactive task. Complete sets current time as actual completion. Pause and complete close matching active timer.

`python scripts/worklog.py task set-status ID STATUS` -> JSON task; statuses `open`, `in_progress`, `testing`, `paused`, `completed`. Paused/completed close matching timer.

`python scripts/worklog.py activity ID --start-time ISO8601 --end-time ISO8601 --kind KIND [--description TEXT]` -> JSON `{ "ok": true, "interval_id": "..." }`. Prefer offset-aware time values; naive values are interpreted as local. Kind: `THINKING`, `REVIEW`, `MANUAL_CODING`, `TESTING`, `RESEARCH`, `OTHER`.

`python scripts/worklog.py migrate` -> JSON imported task count. Imports legacy daily rows without editing them. Do not call repeatedly on every refresh.

`python scripts/report.py YYYY-MM-DD --json [--gap-minutes N]` -> JSON report, `schema_version:1`, `date`, `gap_minutes`, `day_start`, `day_end` (epoch seconds), `metrics`, `tasks`, `task_registry`, `active_manual`. Each `tasks[]` record has `task`, `activities`, `incomplete`, `first_today`, `last_today`, `ai_seconds`, `manual_seconds`, `estimated_seconds`, `union_seconds`. Activity includes `start`, `end` (epoch seconds), `start_time`, `end_time`, `duration_seconds`, `task_id`, `source` (`ai`/`manual`/`estimated`), `kind`, `description`, `result`, `session_id`, `status`. Incomplete entries lack numeric start/end. `metrics` contains `ai_seconds`, `manual_seconds`, `estimated_seconds`, `observed_union_seconds`, `union_seconds`, `task_sum_seconds`, `tasks`, `activities`, `incomplete`. Durations are seconds. Status in task registry reflects current state, not historical snapshot.

`python scripts/report.py YYYY-MM-DD [--open] [--gap-minutes N]` -> prints generated HTML absolute path. No `--open` for extension-managed webview. Render safely; task descriptions are untrusted strings.

`python scripts/worklog.py annotate --session-id SID --task-id ID --task-name TITLE --activity-type TYPE --description TEXT --result TEXT` -> JSON `ok`, `task_id`. Only valid when matching Copilot activity is active. No ability to invent timing; the hook owns timing. Hook commands `session/start/stop/end` expect documented event JSON on stdin and return JSON on stdout.

Errors: nonzero exit code and diagnostic stderr. Do not assume a successful CLI invocation means Copilot really executed a hook. Extension should display failures and refresh after mutations. To show a running timer, use `task status` and compute elapsed from `active.start`; do not count it as confirmed until closed. Keep all writes through CLI to share locking. Suggested commands for first extension: Start/Switch/Pause/Resume/Complete, Add Confirmed Interval, Open Daily Report, Refresh Task List. For automatic idle/focus tracking, add separately; never equate focus with proven work.
