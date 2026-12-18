### Security

- GO-2026-7051 (CVE-2026-97044, excessive CPU use in IDNA processing, published 2026-12-08)
  affects `golang.org/x/net` before 0.64.0 and the standard library `net/http` of Go 1.27
  before 1.27.5: the server takes `golang.org/x/net` 0.65.0, the Go toolchain of the server and
  of the host service moves to 1.27.5 (their changelogs), and the builder image of the host
  binaries of the console end-to-end test follows it.
