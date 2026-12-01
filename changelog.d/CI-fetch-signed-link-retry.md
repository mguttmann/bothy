### Fixed

- `tools/bin/fetch_tools.py` and `tools/bin/tofu_providers.py` fetch a GitHub release asset
  again from its release URL when the signed redirect link is refused as expired (HTTP 618
  `jwt:expired`, or 401 and 403 from the signed host): a bounded number of tries with a pause,
  each with a fresh signature; the pinned sha256 still decides over the bytes.
