### Fixed

- Text the agent writes in front of a tool call no longer shows up as a message when Hermes sends it
  late, for example in front of the error text after the next model request failed at once. It stays
  progress in the live box. The fault came with Hermes `v1.0.5`; `v1.1.2` is fast enough to show it
  (D-ADAPTER-INTERIM-3).
- An answer the agent writes beside a tool call such as its task list arrives, exactly once, when the
  model adds nothing after it (an empty reply or only `NO_REPLY` or `[SILENT]`), says the same words
  again, or runs into the iteration limit. With streaming on it could be lost, and with streaming off
  it could carry a note about failed formatting (D-ADAPTER-INTERIM-3). This also holds for a very
  short answer, with a file or a footer behind it, and for a person who writes again meanwhile.
- An answer no longer arrives twice when the server takes a few seconds for it, nor with a copy "Response
  formatting failed" when the server is away for a moment (D-ADAPTER-INTERIM-3).
- An answer written while the server is away, for example during its restart, is no longer lost: the run
  waits until the server takes it. An answer the server refuses then, also because the agent may not
  write there any more, ends the run as failed at once, and the log names the run and the code
  (D-ADAPTER-INTERIM-3).
- When a turn ends well and Hermes sent nothing for its final text, the adapter posts that text once and
  logs `final_not_sent` (D-ADAPTER-INTERIM-3).
- On a busy machine a text no longer arrives as a message because Hermes sends it before the adapter
  has heard of the reply; an answer to a follow-up no longer arrives twice for this reason.
- In a run that a team member's request started, the model gets the rule for `bothy_message` as soon
  as a person has written into the run and a new turn starts (D-HERMES-V1-12).
