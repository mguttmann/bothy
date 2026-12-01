### Fixed

- A chat whose history cannot be read (a server error, no connection) shows the reason with
  "Try again" instead of an empty column, and a page of earlier messages that fails shows its
  reason instead of loading without end; both read again when the connection returns. A defect
  of the app while loading is reported instead of being hidden.
- The open "Mentions" view shows a new mention as soon as it arrives instead of only after
  opening the view again, marks mentions you have not read yet as "Unread", and loads again
  when the connection returns after a failed first page.
- The session column follows the thread: after `/new`, `/resume` or a change on another device
  it shows the current agent session, and the thread cost and the run count update when a run
  ends.
- Logging in, the step-up and logging out no longer hang without feedback when the server stops
  answering, and "Log out" shows that it runs.
- A dead connection no longer blocks the uploads of a channel: an upload part whose data stops
  moving ends after `client.http_send_idle_timeout` and is sent again.
- Terminal tabs stop waiting after `client.terminal.connect_timeout`, the scrollback search jumps
  to the matching line, and the reason of an ended terminal is in the app's language.
- While a desktop sign-in waits for the browser, the login screen says so, and "Cancel" ends the
  attempt.
- A device whose clock is wrong can still log in and stays logged in: the app takes the server's
  time from a rejected device proof.
- When the server keeps rejecting the device's proof, the app names the cause and the way to log
  in again instead of "Login failed" or a silent retry.
- The server address field no longer overwrites what you typed.
- A long chat scrolled far back no longer gets slower with every new message once you return to
  the newest message or leave it.
- The web console ends a request whose server never answers instead of waiting forever, and a
  terminal keeps running while the browser stores a host key.
- Opening or attaching a terminal in the web console no longer logs out other requests that were
  running at the same time.

### Added

- `/new` and `/resume` confirm what they sent.
- Earlier agent sessions in the session column show their model, cost and time span.
- The web console lists your running terminal sessions on a host's page, including ones a reload
  or another device left running, with "Reattach", "End" and the remaining time.
