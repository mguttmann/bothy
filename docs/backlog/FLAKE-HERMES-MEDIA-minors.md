# Open minors of FLAKE-HERMES-MEDIA

Collected minors without a fix from the review of the media test flake fix; the next run in the
Hermes adapter reads and takes them along.

- The static rule `test_no_fake_hermes_test_reads_a_model_request_by_its_position`
  (`tests/unit/test_static_rules.py`) does not see an alias (`r = rig.model.raw; r[-1]`),
  `list(rig.model.raw)[-1]` or `rig.model_requests()[-1]`. No test uses these positionally today;
  `test_security.py` slices `model_requests()[before:]` with a bound measured before, which is
  legitimate.
- `_last_user_text` in `tests/fake_hermes/test_media.py` waits for Hermes's title request until the
  bound of `rig.until`; should a later pin drop that request, the five tests fail loudly with
  "Hermes's title request" rather than silently.
