### Added

- `POST /api/v1/console/session/view-as` (`startViewAs`, action `access.view_as`, step-up and
  audit as before) starts the stored "View as person" of a console session; any other session or
  credential gets `403 forbidden`.

### Changed

- `getThreadCosts` takes `cursor` and `limit` and answers one page of `runs` with `next_cursor`;
  `totals` still sum the whole thread. The run sums are computed in SQL over the valid entries
  only. Without `limit` a page holds `api.page_size_default` runs, as every list.
- `listMyNotificationPreferences` takes `cursor` and `limit` and answers one page with
  `next_cursor`; without `limit` a page holds `api.page_size_default` rows.
- `viewAsUser` (`GET /api/v1/users/{user_id}/view-as`) is a snapshot only: it no longer stores
  the view on a console session. The console starts the stored view with `startViewAs`.
- The lists of the webhook subscriptions of an app and of an agent answer at most
  `api.page_size_max` subscriptions, the oldest first.
- The badge count reads only the person's notification levels on the counted threads, their
  channels and their spaces.

### Fixed

- The notification levels of a deleted space, channel or thread are removed when its content is
  purged, so they no longer stay listed.
