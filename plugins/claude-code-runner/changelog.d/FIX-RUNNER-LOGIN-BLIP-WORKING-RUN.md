### Fixed

- Background mode: a working session is no longer stopped, and its run no longer ends
  `billing_mode_mismatch`, because one request of Claude Code lacked the stored login. When the
  session showed the login before, the output of that request is withheld and the session goes
  on; the next request with the login lets the output take effect, once and in order. When the
  turn ends first, `claude auth status` is run again and decides whether the answer is posted.
  A second request without the login in a row, or 10 minutes without a request (a running tool
  call does not count), still ends the run. New log line: `counter_check_login_checked`.
- A run the login check ends names that cause in the thread (`login_unproven`) instead of
  claiming that Claude Code is logged in for another billing mode.
