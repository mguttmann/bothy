### Fixed

- Client: the iPhone app no longer loses its session when iOS suspends it during a token
  refresh in the background. The refresh now runs in a background task from the request until
  the new refresh token is stored; before, the app could keep the old token, present it again
  after the server's grace period, and the server ended the session, so the app deleted its
  local data and needed a new device approval.
