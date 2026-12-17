### Changed

- Tested against Hermes Agent `v1.0.6` (commit `bfc3c81caa28`, new pin). The distribution gained
  the top-level modules `hermes_secret_port` and `storage_space`, and its platform base class no
  longer has the unused `format_tool_event` and `render_message_event`. After a stop, Hermes no longer
  starts a turn with the late result of the interrupted delegation (D-HERMES-V1-9). The command
  and toolset tables are unchanged.

### Fixed

- On Hermes `v1.0.1` and later the adapter binds Hermes' own secret scope for its reads outside a
  turn again, so an env-only key of the launch profile is found on a multiplexing gateway; it
  still works with `v1.0.0`. A Hermes where this binding cannot be imported is reported as
  untested instead of falling back silently (D-HERMES-V1-8).
