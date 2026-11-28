### Fixed

- The fake server answers `getRunContext` of a run whose trigger is not a message with
  `409 conflict` and reason `trigger_kind_without_context`, as the server now does, instead of
  `500 internal_error`; the generated types know the `409`.

### Added

- The generated types know `AgentRuntimeStatus.degraded_reasons`, and the fake server answers
  the reasons of a degraded heartbeat in its presence.
