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
