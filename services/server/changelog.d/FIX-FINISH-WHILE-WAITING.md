### Fixed

- A run whose question or approval nobody answered ends `completed` when the agent went on without
  the answer. Before, `finishRun` answered `409 invalid_state_transition`, the finished run kept
  waiting until the server failed it as interrupted, and its usage and costs were lost.
