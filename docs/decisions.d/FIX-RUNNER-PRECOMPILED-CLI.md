# FIX-RUNNER-PRECOMPILED-CLI The contract subset holds a precompiled CLI

The operator's update chain rejected every Claude Code version after 2.1.337 (2.1.341 on
2026-12-11 up to 2.1.351 on 2026-12-17) with the same two failures of the contract subset:
`test_recorded_stream_fields_equal_the_installed_cli` (`ValueError: no schema of system/init in
the CLI's file`) and `test_pinned_cli_knows_the_names_of_background_mode` (the token "Send files
to another Claude Code session" missing). Run by hand on 2026-12-17 against the npm packages
of the platform: 2.1.326 and 2.1.337 pass, 2.1.339, 2.1.345 and 2.1.351 fail the same way.

Cause, read in the files: up to 2.1.337 the file holds the bundled JavaScript source, with the
message schemas as object literals (`{type:X("system"),subtype:X("init"),...}`) and every stream
discriminator as a string literal (`"background_tasks_changed"` 19 to 20 times). From 2.1.339
the file holds the CLI's code compiled and a table of its strings, run together without
quotes: no schema literal and no quoted discriminator is left (2.1.351 also carries a
segment of machine code of their own), the names are still there. The SendFile description is a
template with an em dash; the compiled build keeps that string only in UTF-16, the source build
had it in UTF-8 as well. The Linux x64 package of 2.1.351 shows the same.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-RUNNER-PRECOMPILED-CLI-1 | 2026-12-17 | A name counts as in the CLI's file in its UTF-8 or its UTF-16 form (`record.named`), for every token test of `test_pinned_cli.py`. | Both are the same string of the CLI; the compiled build stores a string with a character beyond Latin-1 in UTF-16 only. |
| D-FIX-RUNNER-PRECOMPILED-CLI-2 | 2026-12-17 | A file is precompiled when it names every discriminator of `_DISCRIMINATORS` and none of them as a quoted string literal (`record.precompiled`). Against such a CLI the field test holds the recorded field table in two parts (`record.precompiled_changes`): every recorded name (schema members, `written_only`, `background_task`, `usage`, the value lists, the task types, the workflow type, the workflow agent members) must be in the file, and the scenario of `agent_tree_<pin>.jsonl` runs again against the stand-in, where every message the recorded turn wrote must come again with every member it had there (`system/init` reduced as the recording keeps it), and so must the members of workflow agent entries, background task entries and task `usage`; a task status or command state outside the recorded value lists fails, a recorded task type the fresh turn no longer starts fails when the runner maps it. Additions are named in a warning, as for a source build. | The schemas cannot be read from a compiled file. A fresh run proves the members the runner reads where the recorded turn writes them, which is stronger than a schema (it is what the CLI writes), and it now also holds `workflow_progress` and `owned_by_subagent`, the two open minors of D-FIX-RUNNER-CONTRACT-TOLERANT-2. The positive test of the build keeps a source build whose schema reader breaks on the strict path: it still fails there. |
| D-FIX-RUNNER-PRECOMPILED-CLI-3 | 2026-12-17 | `record.UNREAD_GONE` names recorded schema members a newer CLI dropped that the runner never reads, per message; such a member is dropped (warning), not lost, on both paths. It holds `assistant` `batch_tool_uses` (an `@internal` member of the CLI, present in 2.1.337, absent from 2.1.339 on), and `tests/unit/test_record.py` holds that no file of the runner's source names a member of the list. | The rule of D-FIX-RUNNER-CONTRACT-TOLERANT-1 stays strict for message members, because `READ_TOKENS` is not complete; each exception is a ruling read against the runner's code, like the task types of D-FIX-RUNNER-CONTRACT-TOLERANT-3. |
| D-FIX-RUNNER-PRECOMPILED-CLI-4 | 2026-12-17 | `record.py` refuses a precompiled CLI; the pin stays 2.1.326. | Its field table is read from the schemas of the file. Moving the pin to a precompiled version needs a recording that takes the members from recorded turns only; that is a change of the recording format, not of this fix. |

## Not covered

- Against a precompiled CLI a member of a message the recorded turn does not write (`tool_progress`,
  `system/status`, `system/api_retry`, the error members of `assistant` and `result`) is held only
  by its name in the file; the string table shares no structure, so a name used elsewhere in the
  CLI passes. `test_refused_request.py` runs the error members the retry relies on.
- A new value of the task status or command state lists that the recorded turn does not produce
  shows only in a run that produces it.
