### Fixed

- The command reconciliation removes undeclared commands before it registers new ones. Before, an
  agent with `command.max_per_principal` commands could never replace one: the refused registration
  ended the reconciliation at every connect.
- A command the server refuses no longer stops the others. The warning names the command, the
  problem code and the pointer and code of each field error.

### Changed

- The `FakeServer` refuses a command beyond `command.max_per_principal` (100) with `limit_reached`.
