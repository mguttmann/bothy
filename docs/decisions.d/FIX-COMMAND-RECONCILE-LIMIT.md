# FIX-COMMAND-RECONCILE-LIMIT The command reconciliation makes room before it registers

Cause: `reconcile_commands` (Python) and `reconcileCommands` (TypeScript) registered and updated
before they removed. The server counts live commands before it inserts (09 10.2), so an agent with
`command.max_per_principal` commands, one of them undeclared and one new, got `400
validation_failed` with `limit_reached` for the new one. That answer ended the whole
reconciliation, the undeclared command was never removed, and every later connect failed the same way.

| No | Date | Ruling | Reason |
|---|---|---|---|
| D-FIX-COMMAND-RECONCILE-LIMIT-1 | 2026-12-22 | Undeclared commands are removed first, then missing ones registered and changed ones updated. This replaces the order of D-M2-29-12 and D-M2-30-8. | Removed commands do not count towards the limit. |
| D-FIX-COMMAND-RECONCILE-LIMIT-2 | 2026-12-22 | A refusal of one command (400, 403, 404, 409, 412) is logged as a warning with the command name, the problem code and the pointer and code of each field error, and the others go on. A `409` on register stays an info line; the TypeScript SDK does not log a `404` on a removal, the command is gone. A failed login, a rate limit after the client's retries and a server failure still end the reconciliation. | The first group is about one command; the second would meet every following request too. |
| D-FIX-COMMAND-RECONCILE-LIMIT-3 | 2026-12-22 | After `limit_reached` no further command is registered in this reconciliation (one warning per command); updates go on. | The removals are done, so no later registration can pass; trying each one only uses up the rate limit. |
| D-FIX-COMMAND-RECONCILE-LIMIT-4 | 2026-12-22 | The TypeScript record (`CommandStore`) keeps the ID of a command whose removal or new registration was refused, except after a `404` on the removal, and it is saved with every accepted change also when a failure ends the reconciliation. | The command may still be on the server, and the record is the only way to remove one that no served channel lists. |
| D-FIX-COMMAND-RECONCILE-LIMIT-5 | 2026-12-22 | `check-profile` waits, within `--wait`, while the platform is `retrying`; at the end of the wait that state still fails. | Hermes logs the connect before the server's event source is ready and shows `retrying` until then. |

## Open: an agent without a served channel cannot read its own commands

`listServedChannels` returns the channels whose effective operator is the agent. An agent that is
only a guest, or only talks in dm channels, gets an empty list, so the SDK takes every declared
command for a new one: each registration answers `409` (or `limit_reached`), and updates never
arrive. Undeclared commands stay as well, except those in the TypeScript record.

Not fixed here, because no small change in the SDK solves it:

- `listChannelCommands` needs a channel, lists only commands offered there and nothing in a dm
  channel; `getCommand` needs the ID; the `409` on register does not name the existing command.
- A guest agent might find channels that offer its commands by walking the spaces and channels it can
  see, with many requests at every connect; that does not help an agent in dm channels only, and
  whether an agent may read these lists was not checked.
- A local record as in the TypeScript SDK knows only commands registered since the record exists, so
  it does not help an agent that already has commands.

Proposed: an operation `listOwnCommands` (`GET /agents/me/commands`) that returns the live
commands of the calling agent (the store already has `LiveCommandsOfOwner`). Both SDKs read their
own commands from it and fall back to the served channels when an older server answers `404`. The
record of the TypeScript SDK is then only needed for that fallback. This changes the API contract
and the action catalogue, so it is a ticket of its own.
