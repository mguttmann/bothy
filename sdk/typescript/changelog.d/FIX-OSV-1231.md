### Security

- The SDK requires ws 8.23.4 or later (`^8.23.4`), which fixes four ways a peer can stall, crash or
  exhaust the memory of the process (GHSA-25qv-j4h4-x525, GHSA-8862-65x6-997w,
  GHSA-rx28-c24h-x234, GHSA-w7p6-25gg-jppr). The SDK uses ws only in the FakeServer of
  `bothy-sdk/testing`.
- The development tools take js-yaml 4.3.3, which fixes GHSA-2xrw-5p2q-h55j; no runtime dependency
  of the SDK contains js-yaml.
