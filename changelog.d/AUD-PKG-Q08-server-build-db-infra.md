### Added

- Compose healthchecks for Tailscale, SeaweedFS, Prometheus, Alertmanager, Tempo and Grafana; the
  installation guide says who reacts on `unhealthy` and which alerts cover each service.
- `make print-image` prints the default server image; `infra/compose/smoke.sh`, `e2e.sh` and
  `demo.sh` read it there and share their helpers in `infra/compose/lib.sh`.

### Changed

- Renovate has an update path for every pinned version and image digest, including pgBackRest,
  restic, ScanCode, cosign and the test images; the pre-commit manager is on, and a test holds
  every `# renovate:` marker to a manager.
