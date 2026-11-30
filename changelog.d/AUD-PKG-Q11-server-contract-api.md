### Changed

- Console: "View as person" starts the stored view with `startViewAs`
  (`POST /console/session/view-as`) instead of `viewAsUser`, which the server now answers as a
  snapshot only.
- Apps: the notification levels are read from every page of `listMyNotificationPreferences`,
  which the server now pages.
