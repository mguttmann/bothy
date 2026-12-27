### Fixed

- Background mode: a session is no longer stopped because the very first request of its new
  process lacked the stored login, which happened when several sessions started at the same
  moment. Its output is withheld until the next request shows the login, and then takes effect
  once and in order, also when the answer began with a tool call. A second request without the
  login in a row still ends the run, and an answer without a tool call still gets the one retry.
- A runner that takes over a running turn after a restart knows that the last request lacked the
  login, and a stop during the login check at the end of a turn no longer releases the withheld
  output.
