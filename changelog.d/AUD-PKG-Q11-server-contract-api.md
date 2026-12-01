### Changed

- Console: "View as person" starts the stored view with `startViewAs`
  (`POST /console/session/view-as`) instead of `viewAsUser`, which the server now answers as a
  snapshot only.
- Apps: the notification levels are read from every page of `listMyNotificationPreferences`,
  which the server now pages.

### Fixed

- The administration shows the reason the server names for a disabled or paused outgoing webhook
  subscription, including a retry period that ran out, the uninstall of the app, the delivery
  quota and the lost range of a gap, instead of guessing it from the newest delivery. A server
  that names no reason still gets the neutral text.
