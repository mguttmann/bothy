# Minors of FIX-WIN-KEY-WIPE

Not fixed on their own. The next run in `packages/device_key`, `apps/client/lib/onboarding` or the
wipe reads and takes them along.

- A pairing whose device the server knows as revoked (an expired session kept it) ends as expired
  and does not create new keys as a refused login does (FIX-WKW/7); a login on E2 does.
- `DeviceKeyStore::Sign` looks a key up again after a failure without comparing it with the key it
  had opened. For a session of a build before the random scope another TPM identity can hold an
  older key of the same name; the server refuses that proof, so nothing but the message differs.
- Key files of an earlier TPM identity stay on the disk of a Windows device, unused.
- The CI has no TPM, so `tpm_path_when_available` never ran on one there.
- A key that answers `internal` or `not_available` while the app runs leaves the main view with
  failing requests; E1 with the wait comes at the next start (only `key_invalidated` ends the run).
- `InstanceServices.sessionKeysUsable` reads the key and does not sign with it. A key that opens but
  never signs would not lead to E1; whether a TPM does that is not known. Logging out helps.
- "Log in again" on E1 is not remembered before the wipe starts: an app that stops in the middle of
  it asks again at the next start, and a key that is back by then opens the session with an empty
  local database, which it loads again.
- The app keeps one entry of an unfinished wipe. When the wipe of a later session on the device fails
  too, its entry replaces the one of the older key, which then stays in the store, unused.
- `_keysUnusable` leaves the end of the account to a wipe the engine has begun meanwhile
  (`InstanceServices.ending`); no test forces that moment.
- An unreadable marker together with a provider that does not open lets `DeviceKeyStore::Delete`
  report success although the key stays; the new scope makes that harmless.
- One start can use two of the tries of `UnfinishedWipe.maxKeyTries`; the cost is an unused key.
- Windows: a "Log out" in the same moment in which the key is found unusable can be lost: E1 then
  waits for the key and the data stay until "Log in again" (`_keysUnusable` and `_waitForKeys` of
  the onboarding controller against `logout`).
