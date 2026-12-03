# Open minors of the Hermes pin updates

Collected minors without a fix from the review of the pin update to Hermes Agent main
`1c4915270ca5`; the next run in the Hermes adapter reads and takes them along.

- `platform.py` imports `tools.slash_confirm`, `tools.approval`, `tools.clarify_gateway` and
  `tools.process_registry`. At the pin these are generated shims onto `approval.*` and
  `terminal_backends.process_registry`; upstream `hermes_agent/compat/required_names.py` keeps the
  names, so nothing breaks, but the adapter depends on the shims for these four modules. Importing
  the new names first with a fallback, as for `agent.hook_output_spill`, would end that.
- Spec 09 names `tools.process_registry` (17.12) and `tools.slash_confirm.resolve` by their old
  names; they match the code, which uses the old names, and move with the item above.
