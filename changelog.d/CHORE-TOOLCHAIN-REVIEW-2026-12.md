### Security

- Pin review of the toolchain: cosign 3.1.7, nfpm 2.49.2, OpenTofu 1.13.14 and, in the Node
  development tools, node-forge 1.6.0, each for published advisories. The setup of a host with the
  OpenTofu module `generic-vm` installs cosign 3.1.7.
- The macOS app embeds Sparkle 2.11.1, which fixes an escape from the app sandbox through the
  update installer (GHSA-rw5q-p75w-q253) and memory errors in delta updates
  (GHSA-gp69-q8j4-86h7).
