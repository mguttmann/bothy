### Changed

- The run history and the active-run lists filter by the channel of a run in the database instead
  of passing every thread of the visible channels, so a history page reads a bounded number of
  rows per visible channel however many threads an import brought. A new nullable column
  `runs.channel_id` holds that channel; the new periodic job `runs.channel_backfill` fills it for
  existing runs in small batches after the upgrade, and a thread move updates it.
- The privacy export reads a person's runs and interactions in pages instead of all at once; the
  upgrade builds two indexes (`runs_triggered_by_idx`, `interactions_principal_created_idx`)
  concurrently.
- A run patch reads only the steps it names (plus the step count and the highest ordinal when it
  adds steps) instead of every step of the run; only a patch that pushes a run over
  `run.max_steps_persisted` still reads all steps for the summarization.
- Suspending or uninstalling an app no longer disables all of its card components in the one
  transaction of the owner action: the new job `apps.cards_disable` disables them afterwards in
  bounded pages, each in its own transaction, up to a cutoff taken at the suspension, so cards the
  app posts after a later resume stay active. The audit entries of `app.suspend` and
  `app.uninstall` carry `components_disable_scheduled` instead of the count `components_disabled`.
- The suspension or uninstallation of an app stores a cutoff on the app in the new nullable
  column `apps.cards_cutoff_id`; until the job `apps.cards_disable` has disabled the app's older
  cards and cleared it, their components are refused, also after the app is resumed. A second
  suspension only raises the cutoff. The job logs the app and the number of disabled components
  when it ends.
