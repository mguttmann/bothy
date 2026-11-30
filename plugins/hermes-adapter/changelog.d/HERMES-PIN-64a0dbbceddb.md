### Changed

- Tested against Hermes Agent main `64a0dbbceddb` (new pin). Hermes folded several commands into
  others, so the command table drops the names its gateway no longer dispatches. The new gateway
  commands `/billing` (Nous credits and plan), `/platforms` (pauses or resumes a platform's
  reconnects) and `/reload` (`.env`, MCP servers, skills) act on the whole Hermes profile and are
  refused like the commands they replace, so they are never registered.
