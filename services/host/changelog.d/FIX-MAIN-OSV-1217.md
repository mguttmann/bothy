### Security

- Go toolchain 1.27.4 to 1.27.5 (`toolchain` of `go.mod`): the standard library advisory
  GO-2026-7051 in `net/http` of Go 1.27 before 1.27.5. The module does not require
  `golang.org/x/net`.
