### Changed

- Computer use (SR13): a team run whose input is the copy of the owner's own message in a
  member's work thread (`team_inputs.source = 'owner'`, origin human, written by the run's
  `triggered_by`) counts as the owner's own run, so a team channel member may control the owner's
  desktop on the owner's order. A team run of another member's input stays refused with
  `computer_not_owner_run`.
