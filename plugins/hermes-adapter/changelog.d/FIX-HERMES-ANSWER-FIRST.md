### Fixed

- A person who writes while Hermes works now gets a short answer as a message of the thread while
  the run goes on. The adapter asks the model to answer a follow-up before its next tool call and
  posts that one reply; other text in front of tool calls stays progress in the live box. The
  answer mentions nobody, so it hands no work to a team member. This holds also while the run has
  background work and Hermes goes on with the result of a finished command.
- `install` sets `TERMINAL_MAX_FOREGROUND_TIMEOUT=120` in the profile's `.env`, unless the operator
  set a value: a command that asks for more than two minutes runs in the background, so a message is
  read sooner. Run `install` again and restart the gateway of an existing profile.
- A follow-up no longer stays without an answer when the model writes the answer into its thinking only:
  the adapter refuses its next tool calls until it has written to the person, for a limited number of replies.
- The adapter posts the answer to a follow-up itself. It no longer gets lost when Hermes goes on after a
  text, removes thinking from it or does not send the same text twice, and the tool calls stay refused
  until the server has the message. The same answer to a second question is sent again.
- These messages pass the clean-up of Hermes: secrets are masked, also with `security.redact_secrets`
  off, and `MEDIA:` tags are removed. A text that cannot be cleaned is not posted.
- A message of `bothy_message` no longer hides the same final answer of a later Hermes turn, nor a final
  answer with a mention, which hands work to a team member.
- A message written in the first moments of a turn no longer stays without an answer. Hermes keeps such
  a message for its next turn; the run now waits for that turn (D-HAF-10), also when Hermes does not
  stream and the server needs a moment to store the answer in front of it (D-HAF-11).
  A message counts as answered only once the server has the answer.

### Added

- Hermes tool `bothy_message`: during a long run the agent sends a finished answer at once instead of
  at the end of the run. Every profile has it after an update of the adapter and a restart.
