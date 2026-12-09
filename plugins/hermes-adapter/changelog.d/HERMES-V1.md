### Changed

- Tested against Hermes Agent `v1.0.0` (commit `2e0157dd9307`, new pin). The pin follows the
  newest upstream release instead of the main head, because the installations run that release
  without local patches (D-HERMES-V1-1); the daily workflow proposes the next release. No Hermes
  internal the adapter uses changed, and the command and toolset tables are unchanged.
- The temporary root of the recording and the Fake-Hermes tests never lies in the account home,
  so a test gateway is never taken for a live Hermes session (D-HERMES-V1-6).

### Fixed

- On a multiplexing Hermes `v1.0.0` gateway the heartbeat and the run start no longer fail with
  `UnscopedSecretError` (an unknown credential and a billing mode mismatch), and speech to text
  no longer reads as off or fails to transcribe: the adapter binds the secret scope Hermes binds
  for its profile for the reads it makes outside a turn, including env-only keys of the launch
  profile (D-HERMES-V1-7).

### Removed

- The test reproduction of the host patch that cut the OAuth system text to 3000 characters; the
  patch is gone and `v1.0.0` has no such setting (D-HERMES-V1-2).
