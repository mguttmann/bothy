# Minors of V3-APP-FILES (draft attachments, file flows)

Collected, not fixed on their own; the next run in `apps/client/lib/composer` or
`apps/client/lib/files` reads and takes them along.

- `AttachController.restore` adds the chips of the draft, of waiting upload entries and of kept
  copies without checking `message_max_attachments`; above the limit every draft write is refused.
- `ThreadActions.uploadAgainOn` takes over `clear_draft` of the refused message, so text typed
  after the refusal is cleared on the server with the new send (the same as "Send again").
- `_sweepNotes` reads every note of the outgoing folder on every send of a thread.
- A message confirmed by its echo while the request's answer was lost keeps its local copies until
  the instance folder is wiped (`AttachmentMessageOps` deletes them only on a `2xx` answer).
- A voice message refused with `file_not_attachable` offers "Upload again", which only discards
  it: the recording was deleted after its upload.
- "Upload again" has no busy guard and does not check that the entry is still failed: two calls at
  once leave a second message waiting for an upload that failed (`ThreadActions.uploadAgainOn`,
  red team of the first round, reproduced in a throwaway test).
- The E2E voice flow checks that `transcript.request` is missing right after the voice tile shows,
  which also holds while `serverTranscribesProvider` still loads.
- Uploads of a share that stopped before its message was written come back as composer chips of the
  thread after a restart (`_restoreEntries`; read in the code, not reproduced).
