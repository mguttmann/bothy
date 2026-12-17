### Fixed

- The real-CLI contract tests accept Claude Code 2.1.339 and later, which ship precompiled: their
  file holds the CLI's strings but no JavaScript source, so the message schemas the stream field
  test read are gone, and a string with a character beyond Latin-1 is kept only in UTF-16. A
  name now counts in the file in its UTF-8 or its UTF-16 form, and against a precompiled CLI
  the field test holds every recorded name against the file and runs the recorded agent turn
  again against the local stand-in for the API (no login, no model call): every member, nested
  member and task type the turn wrote at the pin must come again, and a task status or command
  state the recording does not list fails. `record.py` refuses to record a precompiled CLI.
- The member `batch_tool_uses` of `assistant`, which Claude Code 2.1.339 removed and the runner
  never reads, is named in a warning instead of failing the field test.
