### Changed

- The app keeps the attachments of a thread's composer in its draft: the draft names their
  uploaded files, so they survive a restart, show on another device and are not deleted by the
  server after `file.unattached_ttl`; an upload that waited when the app quit shows as a chip
  again. A send whose file the server deleted anyway offers "Upload again" from the copy on the
  device (V3-APP-FILES).
