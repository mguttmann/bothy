### Added

- Groups can be created from a login provider's group claim (provider and claim value) in the
  desktop app and the console.
- Person and group pages list their access grants with Revoke; deleting a group names the grants
  that end with it.
- An owner can correct another person's display name.
- Owners see the open terminal sessions of a host and can end each one with a reason, in the
  desktop app and the console.
- App subscriptions can change their address and event types and renew their HMAC secret; an app
  update offers to move subscriptions to a new events address.
- Revoking the last webhook of an incoming app offers to uninstall it; a new webhook in that
  channel reuses the existing incoming app.
- Maintenance windows can be announced in advance with a planned start in your time zone.
- Dates of memberships, grants and the audit filter can be picked from a calendar.

### Changed

- The audit log names agents and apps, offers the known actions, and its CSV includes the entry
  ID and the details with the reason.
- The administration names every section; the web-only import section no longer shows its raw
  path segment.
- The admin screens no longer assume the default fingerprint length or DPoP rule of the server
  and show the server's answer instead.
- The status page form leaves the name length to the server and shows its error at the field.

### Fixed

- The group filter of People finds every member, not only those on the loaded page.
- An expiry or last day in the past is refused with a message instead of being sent.
- The login provider form no longer overwrites a change another owner made meanwhile; it asks
  you to reload.
- Values from a newer server (person state, LLM login, tool class, billing mode, subject kind,
  access level, capabilities, app scopes) show as Unknown in the administration instead of as a
  harmless known value or not at all.
