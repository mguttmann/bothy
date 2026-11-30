### Changed

- After a deletion, Undo stays as long as the server allows it and also works with Cmd+Z or
  Ctrl+Z.
- The web console warns before your session ends and lets you stay signed in without losing
  open forms.
- The sidebar and forum lists no longer read every channel again when a message arrives, and
  the sidebar redraws only the rows whose data changed.
- The quick switcher searches thread titles with one indexed query and waits briefly while you
  type.
- The project dialogs use the app's own buttons and step icons, and screen readers announce
  every step and folder state.

### Fixed

- A sidebar order, archive or pin that the server refuses returns to the server's state instead
  of staying changed on this device; a change and the write that sends it are stored together.
- Deleting a space, channel or chat always says why it failed, also for errors the app did not
  expect.
- The project banner no longer looks like "ready" when the app could not check the project, and
  it no longer asks the server for people who cannot manage the project.
- Image previews show the reason of a failed download, like the attachment tile.
