### Security

- `golang.org/x/net` 0.62.0 to 0.65.0 and the Go toolchain 1.27.4 to 1.27.5 (`toolchain` of
  `go.mod`, the builder image `golang:1.27.5-trixie` of the server and of `bothy-postgres`):
  GO-2026-7051 (IDNA processing in `golang.org/x/net/idna` and `net/http`) fails the gate
  `osv`. `go get` raises the other `golang.org/x` modules the new release asks for, and
  `go mod tidy` lists `gopkg.in/yaml.v3`, which two tests import, as a direct requirement.
