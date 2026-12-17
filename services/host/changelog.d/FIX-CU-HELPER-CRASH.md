### Fixed

- Windows computer helper: it no longer crashes (`0xc0000005` in crypt32) when a program signed
  through a system catalog, such as the Start menu, is the frontmost app; the signer comes from
  the provider data of `WinVerifyTrust` for embedded and catalog signatures alike.
- Windows: the host service starts the computer helper again after its connection broke, through
  the scheduled task `\bothy-host\computer-helper-start` that the host MSI registers with the
  feature `ComputerHelper` (waits of 5 s to 10 min, at most five starts an hour, log codes
  `computer_helper_restart` and `computer_helper_restart_capped`). Before, a crashed helper stayed
  down until the next login and the desktop was missing from the list of desktops.
