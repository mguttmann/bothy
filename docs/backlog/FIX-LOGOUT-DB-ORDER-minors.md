# Minors of FIX-LOGOUT-DB-ORDER (the end of the services before the database closes)

Collected, not fixed on their own; the next run in `apps/client/lib/app` or
`apps/client/lib/files` reads and takes them along.

- `outgoingFolderProvider` and `stagedFolder` fall back to the temporary folder of the system
  while no services exist, now also between the first step of a wipe and E7. A file pasted or
  recorded in that moment would lie outside the folder the wipe deletes (no such file was
  reproduced).
- Between the first step of a wipe and E7 the main view shows empty lists, "Offline" and the
  default language and theme.
- `auth.dispose()` (`packages/auth/lib/src/session_core.dart`) awaits the close of its stream
  controller, which a paused listener holds: the data is deleted, but E7 waits. No screen of the
  app leads there; only a provider paused by hand did.
