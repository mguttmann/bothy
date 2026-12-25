### Fixed

- Windows: the key of a device that was logged out is now really deleted from the security chip
  (TPM). Until now that failed, and the app reported at every start that not all data was deleted.
- After a logout, a revocation or a lost key the next login always registers the device with a new
  key. Until now a key that could not be deleted was offered again, and the server refused the
  login for good.
- Windows: a security chip that is not ready yet after the computer started no longer logs the
  device out. The app says that it waits for the key, goes on by itself, and offers to log in
  again.
- A device whose session expired and that was revoked meanwhile can log in again as a new device.
- Windows: after the end of a session by age the next login is the same device again, as on the
  other platforms.
