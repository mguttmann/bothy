### Changed

- Tested against Hermes Agent main `68a579f098e5` (new pin). Hermes moved the delegation units to
  `agent.subagents.background` and speech-to-text to `speech.transcription.transcriber`; the
  adapter imports the new modules and falls back to the old names on an older Hermes. No gateway
  command and no toolset was added or removed, so the command and toolset tables are unchanged.
