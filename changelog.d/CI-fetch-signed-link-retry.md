### Fixed

- `tools/bin/fetch_tools.py`, `tools/bin/tofu_providers.py` and the release download of
  `tools/portability/portability_run.py` fetch a GitHub release asset
  again from its release URL when the signed redirect link is refused as expired (HTTP 618
  `jwt:expired`, or 401 and 403 from the signed host): a bounded number of tries with a pause,
  each with a fresh signature; the checks of the bytes (pinned sha256, signatures) stay as they are.
