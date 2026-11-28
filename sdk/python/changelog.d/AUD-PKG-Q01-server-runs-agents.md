### Fixed

- The FakeServer answers `getRunContext` of a run whose trigger is neither a message nor a team
  input with `409 conflict` and reason `trigger_kind_without_context`, as the server now does,
  instead of `500 internal_error`; the generated `get_run_context` knows the `409`.
