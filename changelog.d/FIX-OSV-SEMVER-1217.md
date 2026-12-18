### Security

- The lock files of the Node development tools, the GitHub app and the TypeScript SDK no longer
  hold a semver release affected by GHSA-rfgr-cjwv-66j6 (CVE-2026-137201, a regular expression
  denial of service in the range parsing of semver before 7.8.6): the Node development tools
  override semver to 7.8.6, which the pinned Sonar scanner still asks for as 7.8.5, and the lock
  files of the GitHub app and the TypeScript SDK take 7.8.6 (for the SDK in its changelog). The
  lock file of the Grafana plugin is updated by its own dependency update; the advisory gate
  `make osv` passes for this advisory once both are in.
