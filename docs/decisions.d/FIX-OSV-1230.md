# FIX-OSV-1230 Five advisories of 2026-12-29 and 2026-12-30 in two lock files

The full scan of `make osv` fails on main (4f0044255) since these advisories were published; no
change of the repository caused them. Sources: the records on https://osv.dev and the release notes
of the packages, retrieved 2026-12-30.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FIX-OSV-1230/1 | 2026-12-30 | `services/server` requires the OpenTelemetry modules 1.48.0 and the `otlplog` exporters 0.24.0, with what `go get` raises for them (among others grpc 1.85.0 and `go.yaml.in/yaml/v3` 3.0.6). `otelhttp` 0.72.0 and `otelslog` 0.21.0 stay. | These are the first fixed releases of GHSA-49pp-h3pg-v763, GHSA-fjhj-hvgg-j937 and GHSA-g3pw-h497-xqr9. GHSA-49pp concerns the server: `otelhttp` records the User-Agent of any request, and the fix is in the exporters. The one change the release notes call breaking lets `https://` in an endpoint win over `OTEL_EXPORTER_OTLP_INSECURE`; no file of the repository sets both. |
| FIX-OSV-1230/2 | 2026-12-30 | GHSA-fjhj-hvgg-j937 is accepted until 2027-02-28 in `services/server/osv-scanner.toml`, for the base module `otlptrace` that is left. | We are not affected: the advisory names `otlptrace` for v1.0.0-RC1 to v1.2.0 only, before the retry code moved into the exporters, and the server has 1.48.0. The OSV record gives that range without an end, so no version can clear it. |
| FIX-OSV-1230/3 | 2026-12-30 | The lock file of the panel plugin takes minimatch 11.0.25 inside the `^11.0.5` range of glob, with `@isaacs/nonrecursive-glob-match` 1.1.14 and `brace-expansion` 5.1.6. | First fixed release of GHSA-p9q2-3w37-w9wr. The releases since 11.0.10 fix matching errors and speed and remove nothing. Only releases of 11 are affected, so the older copies stay as they are. |
| FIX-OSV-1230/4 | 2026-12-30 | `plugins/grafana-bothy-live/package.json` overrides ua-parser-js to 1.0.42. The override goes when `@grafana/faro-web-sdk` asks for a fixed release itself. | First fixed 1.x release of GHSA-xmcr-vgrj-vxj8; its only changes are the two patterns. `@grafana/faro-web-sdk` 2.12.1 pins 1.0.41 exactly. It comes through the `@grafana/*` externals and is not in `dist/`. |
