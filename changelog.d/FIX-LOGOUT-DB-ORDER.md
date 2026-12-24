### Fixed

- Logging out, or losing the session because the device was revoked, now always deletes the data
  on the device. On a phone with a chat or another page open over the list of spaces, the app
  could stop in the middle: it stayed on the page, and the local data and keys stayed on the
  device.
- The app no longer reads its local database after closing it at a logout.
