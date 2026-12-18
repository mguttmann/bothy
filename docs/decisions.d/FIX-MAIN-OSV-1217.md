# FIX-MAIN-OSV-1217 Go advisory GO-2026-7051 in the advisory gate

The daily advisory run on main reports GO-2026-7051 (CVE-2026-97044, published 2026-12-08,
https://osv.dev/GO-2026-7051, retrieved 2026-12-17) for `golang.org/x/net` 0.62.0 in
`services/server/go.mod`. The same advisory covers the standard library `net/http` of Go 1.27
before 1.27.5, the toolchain both Go modules named.

| No | Date | Ruling | Reason |
|---|---|---|---|
| FMO7051/1 | 2026-12-17 | `services/server` requires `golang.org/x/net` v0.65.0, the newest release, with the `golang.org/x` modules `go get` raises for it (`crypto`, `mod`, `sync`, `sys`, `text`, `tools`); `go mod tidy` also moves `gopkg.in/yaml.v3` to the direct requirements, because two tests import it. `services/host` requires no `golang.org/x/net` (only a `go.sum` line of an old `go.mod`), so it gets no requirement change. | The fix is 0.64.0; OSV-Scanner reads `go.mod` and reports every advisory of a listed version, reachable or not, so the modules take the newest release (D-M2-38-1). |
| FMO7051/2 | 2026-12-17 | The Go toolchain moves from 1.27.4 to 1.27.5: the `toolchain` line of both modules, and the builder image `golang:1.27.5-trixie`, pinned to the digest of its image index, in `services/server/Dockerfile`, `services/server/images/bothy-postgres/Dockerfile` and `tools/console-e2e/host-bin.Dockerfile`, with the pin table of `services/server/README.md` and `docs/quality/toolchain.md`. The `go` lines stay. | Go 1.27.5 is released (https://go.dev/dl/, retrieved 2026-12-17) and fixes the standard library part of the advisory, which govulncheck reports on the toolchain CI installs from `go.mod`. |

## Not covered

- The other findings of the same advisory run (filelock in `tools/uv.lock`, dompurify, semver
  and vite in Node lock files) belong to the weekly dependency updates and their own pull
  requests; this change clears only the Go finding.
