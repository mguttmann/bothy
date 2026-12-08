# Open minors of the Hermes pin updates

Collected minors without a fix from the reviews of the pin updates; the next run in the Hermes
adapter reads and takes them along.

None open. The minor of the pin update to `1c4915270ca5` (import `approval.*` and
`terminal_backends.process_registry` before the old `tools.*` names, and the old names in spec 09)
is closed without a change by D-HERMES-V1-5 (docs/decisions.d/HERMES-V1.md): upstream keeps the
old names, an older Hermes has only them, and a Fake-Hermes test shows that they give Hermes' own
objects.
