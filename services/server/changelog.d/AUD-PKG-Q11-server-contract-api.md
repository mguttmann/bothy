### Added

- `WebhookSubscription` names why the server disabled or paused a subscription: `state_cause`
  (`gone`, `max_consecutive_failures`, `retry_max_age`, `gap`, `max_pending`, `app_uninstalled`)
  and, for a gap, the lost range `gap_from_seq` to `gap_to_seq`. The owner's pause or resume
  clears it. Migrations 00133 and 00134 add the three nullable columns and their check.
- `POST /api/v1/console/session/view-as` (`startViewAs`, action `access.view_as`, step-up and
  audit as before) starts the stored "View as person" of a console session; any other session or
  credential gets `403 forbidden`.

### Changed

- The action catalogue generator takes the actions an event type or a WebSocket op mentions, on
  which the app subscription check relies, only from the machine fields `receive_action`,
  `action` and `also_actions` of `docs/spec/actions.yaml` (`also_actions` is new for events),
  no longer from the text of chapter 05, and refuses a text that names an action those fields
  lack.
- `createDm`, `leaveDm` and `listMyDms` are marked in the contract with `x-availability: later`
  and say that the server answers `404 not_found` until V3; a gate keeps the mark equal to the
  operations the server does not serve yet.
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

### Deprecated

- `cols` and `rows` of `TerminalSessionOpen` and `TerminalSessionAttach` are deprecated and no
  longer required: the server never read them, the size travels in the encrypted `start` frame.

### Fixed

- The notification levels of a deleted space, channel or thread are removed when its content is
  purged, so they no longer stay listed.
