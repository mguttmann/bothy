# Minors of V3-APP-FILES (draft attachments, file flows)

Collected, not fixed on their own; the next run in `apps/client/lib/composer` or
`apps/client/lib/files` reads and takes them along.

- `AttachController.restore` adds the chips of the draft, of waiting upload entries and of kept
  copies without checking `message_max_attachments`; above the limit every draft write is refused.
- `ThreadActions.uploadAgainOn` takes over `clear_draft` of the refused message, so text typed
  after the refusal is cleared on the server with the new send (the same as "Send again").
- `_sweepNotes` reads every note of the outgoing folder on every send of a thread.
- A chip of this device's own upload stays when another device removed it from the draft; the next
  draft write of this device names the file again.
- A message confirmed by its echo while the request's answer was lost keeps its local copies until
  the instance folder is wiped (`AttachmentMessageOps` deletes them only on a `2xx` answer).
- A voice message refused with `file_not_attachable` offers "Upload again", which only discards
  it: the recording was deleted after its upload.
