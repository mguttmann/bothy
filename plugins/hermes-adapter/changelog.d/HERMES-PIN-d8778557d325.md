### Changed

- Tested against Hermes Agent `v1.1.2` (commit `d8778557d325`, new pin) and `v1.1.1`. The adapter
  needs no change for either and still runs with the older releases. No Hermes internal it uses
  changed, and the command and toolset tables are unchanged; the distribution gained the top-level
  module `home_retirement`. Hermes `v1.1.2` changes what a thread
  shows in three places: the first turn after a start waits for the profile's MCP servers and says
  so in the live box, results of background commands that are ready together come in one answer, and
  the card for a write to the SSH configuration or a shell startup file shows the change.
- The recording knows the two local ports of Hermes by the port Hermes names, no longer by their
  number, and checks that the new one (RoomLink, since `v1.1.2`) refuses a request without a room
  grant (D-HERMES-V1-10).
