### Security

- A process of your account can no longer switch "Allow computer control" on by writing the computer
  helper's state file and restarting the helper. The helper now starts with the switch off and
  switches on only after your click, or when the host service confirms a switch-on it recorded
  itself; the host service's record cannot be written by your account.

### Added

- `bothy-host computer enable --account <name>` and `computer disable --account <name>` switch
  computer control on or off for an account with administrator rights (`sudo`, or an elevated
  prompt on Windows), for a computer nobody sits at. The host service logs it, and the server shows
  the switch and audits the change.

### Changed

- After this update the switch is off on every computer until you click it once in Computer Helper
  or run `bothy-host computer enable --account <name>` as an administrator; from then on it stays on
  across restarts. `bothy-host doctor` names both ways while the switch is off.
