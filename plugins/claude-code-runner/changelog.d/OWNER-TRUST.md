### Added

- `runner.owner_trust` (off by default): with it the system prompt lets a reply show a key, a token
  or the content of a credential file when the owner asks for it, and lets the session use `sudo`
  on the host, instead of the rule that keeps secrets out of replies.
