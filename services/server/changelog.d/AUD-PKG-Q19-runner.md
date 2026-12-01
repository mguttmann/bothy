### Added

- The server refuses to start when `search.assist.max_candidates` is above `search.page_size_max`
  (start check `search_assist_candidates`).

### Fixed

- A built-in agent's `settings.model` accepts the CLI notation with a selector, such as
  `claude-opus-5-5[1m]`.
- The audit entry `agent.interview` of a builder answer refused with `builder_invalid` carries the
  costs the builder sent.
