### Fixed

- Every Python download of a GitHub release asset in the gates and release chains
  (`tools/bin/fetch_tools.py`, `tools/bin/tofu_providers.py`, the release files of
  `tools/portability/portability_run.py`, bundletool in `tools/distribution/android.py` and
  Sparkle in `tools/distribution/apple.py`) goes through `fetch_tools.download`: when the signed
  redirect link is refused as expired (HTTP 618 `jwt:expired`, or 401 and 403 from the signed
  host), it is fetched again from the release URL with a fresh signature, a bounded number of
  times with a pause; the checks of the bytes (pinned sha256, signatures) stay as they are.
