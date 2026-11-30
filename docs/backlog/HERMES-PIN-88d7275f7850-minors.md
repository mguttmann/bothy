# Open minors of the Hermes pin 88d7275f7850

Collected minors without a fix in the adaptation to Hermes Agent main `88d7275f7850`; the next
run in the Hermes adapter reads and takes them along.

- Spec 09 17.2 and `docs/decisions.d/HERMES-INSTALL-DURABLE.md` call `attrs` the only SDK
  dependency Hermes does not ship. Since `88d7275f7850` Hermes carries `attrs` through its base
  dependency `aiohttp` (Python 3.14); older installs still lack it. The behavior is right, only
  the wording is out of date.
- The refusal reason of `/mute` says it silences the thread. Hermes keys the mute by bot profile,
  platform and `chat_id`, and the adapter's `chat_id` is the channel, so a `/mute` would silence
  the whole channel. Without effect, because the command is refused; wording in
  `hermes_commands.py`, spec 09 17.3, the changelog fragment and the test comment.
- `new_environment` in `tests/fake_hermes_kit.py` still moves `attrs` out of the environment,
  although it now belongs to Hermes itself; the simulation is stricter than a real new
  environment.
- `docs/decisions.d/HERMES-CRON-COMMANDS.md` lists the refusal reasons of the command table
  without the new one (silencing the chat); spec and code name it.
