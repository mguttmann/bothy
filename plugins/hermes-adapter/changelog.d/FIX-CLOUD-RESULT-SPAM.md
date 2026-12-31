### Changed

- An open cloud order keeps the run open, with a step in the run view, and its end starts a turn of the
  agent in this run, also when the last turn answered long ago.

### Fixed

- No message about an ended cloud order appears in the chat any more. An end that the agent saw with
  `bothy_cloud_status` counts as told, and what ended while no run was open is told to the agent at the
  start of the next run. That holds also when the model could not answer, for example at a usage limit.
