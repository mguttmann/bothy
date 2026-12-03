### Changed

- Tested against Hermes Agent main `2a99d9c5d743` (new pin). Hermes moved its hook spill limit to
  `agent.hook_output_spill`; the adapter imports the new module and falls back to the old name on
  an older Hermes. No gateway command and no toolset was added or removed, so the command and
  toolset tables are unchanged.
