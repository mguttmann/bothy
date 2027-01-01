### Changed

- An open cloud order keeps the run open, with a step in the run view, and its end starts a turn of the
  agent in this run, also when the last turn answered long ago.

### Fixed

- No message about an ended cloud order appears in the chat any more. An end that the agent saw with
  `bothy_cloud_status` counts as told, and what ended while no run was open is told to the agent at the
  start of the next run. That holds also when the model could not answer, for example at a usage limit.
- When the agent has nothing to say about the end of a cloud order, the chat stays empty: the warning of
  Hermes about "only a silence marker" no longer appears there, and the end counts as told.
- A run no longer ends while the last answer of a turn about an ended cloud order is still being sent;
  the server refused that answer before. An end whose answer the server never took is told again.
- A refused cloud order, for example for a repository that the service does not know, no longer tells the
  agent to do the work on the host: it tells the person what is missing and asks first.
