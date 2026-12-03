### Changed

- The run history and the active-run lists filter by the channel of a run in the database instead
  of passing every thread of the visible channels, so a history page reads a bounded number of
  rows per visible channel however many threads an import brought. A new nullable column
  `runs.channel_id` holds that channel; the new periodic job `runs.channel_backfill` fills it for
  existing runs in small batches after the upgrade, and a thread move updates it.
- The privacy export reads a person's runs and interactions in pages instead of all at once; the
  upgrade builds two indexes (`runs_triggered_by_idx`, `interactions_principal_created_idx`)
  concurrently.
