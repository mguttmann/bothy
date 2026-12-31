### Fixed

- Text the agent writes in front of a tool call no longer shows up as a message when Hermes sends it
  late, for example in front of the error text after the next model request failed at once. It stays
  progress in the live box. The fault came with Hermes `v1.0.5`; `v1.1.2` is fast enough to show it
  (D-ADAPTER-INTERIM-3).
- In a run that a team member's request started, the model gets the rule for `bothy_message` as soon
  as a person has written into the run and a new turn starts (D-HERMES-V1-12).
