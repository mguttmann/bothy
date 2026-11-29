### Fixed

- Computer use on a desktop with several monitors no longer works on a monitor the agent does not
  know about (decisions.d/FIX-CU-MONITOR.md). The new action and tool `screens` lists the monitors
  (numbered left to right, then top to bottom, the main one marked) and the app windows on each,
  with the frontmost window and whether a window is minimized or covered; `open_session` returns
  it before the first screenshot. `screenshot` takes `monitor` to work on one monitor for the rest
  of the session (0 follows the frontmost window again). Every image names its monitor and where
  the frontmost window is. Without a choice the helpers follow the frontmost window only while it
  is visible; a minimized or hidden one keeps the monitor shown last. The tool descriptions ask
  for the overview first and forbid moving windows between monitors. The host names the feature
  `screens` in Noise message 2; `bothy-computer-mcp` uses it only at such a host, and the host sends
  the new result members only after the first `screens`, so older versions on either side keep
  working. Between host service and helper the same holds: the host asks for the monitor view in
  every request and sends the new requests only to a helper that answered with one.
