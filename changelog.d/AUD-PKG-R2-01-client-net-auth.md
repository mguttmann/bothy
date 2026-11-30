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

### Added

- `/new` and `/resume` confirm what they sent.
- Earlier agent sessions in the session column show their model, cost and time span.
