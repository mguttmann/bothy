### Security

- The build and test tools use glob 15.0.14 (GHSA-c2rc-mfgr-7g6v, GHSA-hp5p-9wvv-f553,
  GHSA-ph72-6qx5-m2gq, GHSA-w4g8-mp59-hhc3), js-yaml 3.15.3 and 4.3.3 (GHSA-2xrw-5p2q-h55j) and
  ws 8.23.4 (GHSA-25qv-j4h4-x525, GHSA-8862-65x6-997w, GHSA-rx28-c24h-x234, GHSA-w7p6-25gg-jppr).
  The plugin bundle is unchanged: none of these packages is in `dist/`.
