# SPDX-License-Identifier: Apache-2.0
#
# Image bothy-postgres (docs/spec/16-operations.md 2, docs/spec/18-release.md "Server images" rules
# 2 and 4, briefs M7-01 and M7-02): the official postgres:18 plus pgBackRest, restic and
# bothy-backupd. One image
# serves the Compose services postgres and backup; entrypoint.sh picks the role. Build context is
# the repository root; Dockerfile.dockerignore next to this file keeps it to what the image needs:
#
#   docker buildx build --file services/server/images/bothy-postgres/Dockerfile \
#     --build-arg VERSION="$(cat services/server/VERSION)" --build-arg REVISION="$(git rev-parse HEAD)" .
#
# `make postgres-image` calls it this way. No step runs on the target platform, so both platforms
# build natively on any host, without emulation (18 "Server images" rule 2, docs/DECISIONS.md
# D-M7-01-2): the Go builder cross compiles bothy-backupd, the package stage downloads the
# packages of the target architecture on the build platform and unpacks them, and the final
# stage only copies. Base images are pinned by digest (SEC-SC-4, `make lint`); Renovate updates
# the digests, and the golang tag follows the toolchain of services/server/go.mod.

FROM --platform=$BUILDPLATFORM golang:1.27.5-trixie@sha256:0927a69e8e51ee2a7c8a9eebd81faf0dc9b363f3192a7e84f8c9b41635565f3c AS build
ARG TARGETOS TARGETARCH
WORKDIR /src/services/server
COPY services/server/go.mod services/server/go.sum ./
# A transient error of the module proxy is retried (docs/DECISIONS.md PL/33).
RUN --mount=type=cache,target=/go/pkg/mod \
    for attempt in 1 2 3; do \
      GOTOOLCHAIN=local GOFLAGS=-mod=readonly go mod download && break; \
      [ "$attempt" = 3 ] && exit 1; \
      echo "go mod download failed (attempt $attempt of 3), retrying" >&2; sleep 10; \
    done
ARG VERSION
COPY services/server/VERSION ./
# Labels and binary must never disagree: bothy-backupd reports VERSION through buildinfo.
RUN want="$(tr -d '[:space:]' < VERSION)"; \
    if [ -z "$VERSION" ]; then echo "build argument VERSION is required (services/server/VERSION says $want)" >&2; exit 1; fi; \
    if [ "$VERSION" != "$want" ]; then echo "build argument VERSION=$VERSION differs from services/server/VERSION ($want)" >&2; exit 1; fi
COPY services/server/cmd/bothy-backupd ./cmd/bothy-backupd
COPY services/server/internal ./internal
# bothy-backupd reads the configuration schema of the server (internal/wire), which embeds the
# API routes and the migrations.
COPY services/server/api ./api
COPY services/server/migrations ./migrations
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH GOTOOLCHAIN=local GOFLAGS=-mod=readonly \
    go build -trimpath -buildvcs=false -ldflags "-s -w" -o /out/bothy-backupd ./cmd/bothy-backupd

# gosu (Apache-2.0) of the base image, rebuilt from source: the official image ships the release
# binary of gosu, which its maintainer builds with an old Go and does not rebuild for advisories of
# the Go standard library (https://github.com/tianon/gosu/blob/master/SECURITY.md), so the image
# scan of images.yml reports them (docs/quality/gates.md "Advisories", #908). This stage cross
# compiles the same gosu release with the Go toolchain of the build stage and the final stage copies
# it over /usr/local/bin/gosu. The source is pinned by the commit of the release tag; the Go module
# checksum database verifies the module, and the build fails when version.go of that commit names
# another version. GOSU_VERSION follows the gosu of the base image (GOSU_VERSION in its
# environment); an update changes both arguments together: Renovate raises GOSU_VERSION (the
# renovate comment), and the build fails until GOSU_COMMIT names the commit of that tag in the same
# pull request. The entry point of the base image needs
# gosu only when the container starts as root (bothy-postgres runs as 999).
FROM --platform=$BUILDPLATFORM golang:1.27.5-trixie@sha256:0927a69e8e51ee2a7c8a9eebd81faf0dc9b363f3192a7e84f8c9b41635565f3c AS gosu
ARG TARGETOS TARGETARCH
# renovate: datasource=github-tags depName=tianon/gosu
ARG GOSU_VERSION=1.20
ARG GOSU_COMMIT=29b939aa5bd4dc588af765b8248f6e39150d2565
WORKDIR /src/gosu
# A transient error of the module proxy is retried (docs/DECISIONS.md PL/33).
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    set -eu; \
    GOTOOLCHAIN=local go mod init bothy.invalid/gosu-build 2>/dev/null; \
    for attempt in 1 2 3; do \
      GOTOOLCHAIN=local go get "github.com/tianon/gosu@$GOSU_COMMIT" && break; \
      [ "$attempt" = 3 ] && exit 1; \
      echo "go get gosu failed (attempt $attempt of 3), retrying" >&2; sleep 10; \
    done; \
    dir="$(GOTOOLCHAIN=local go list -m -f '{{.Dir}}' github.com/tianon/gosu)"; \
    grep -q "^const Version = \"$GOSU_VERSION\"$" "$dir/version.go" \
      || { echo "gosu at $GOSU_COMMIT is not version $GOSU_VERSION" >&2; exit 1; }; \
    install -D -m 0444 "$dir/LICENSE" /out/doc/gosu/LICENSE; \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH GOTOOLCHAIN=local \
      go build -trimpath -buildvcs=false -ldflags "-w" -o /out/gosu github.com/tianon/gosu

# The packages come from the PostgreSQL project's Debian repository for the Debian release of the
# base image (trixie-pgdg), which the base image already trusts; apt verifies every index against
# the repository key, and this stage checks that key by its fingerprint first. That repository
# keeps only the newest versions of a package, so the stage adds the project's archive
# (trixie-pgdg-archive), which keeps every version and is signed with the same key. The pgBackRest
# version is exact; libssh2 is its one dependency the base image lacks and comes from the signed
# Debian archive of the same release (docs/DECISIONS.md D-M7-01-2).
FROM --platform=$BUILDPLATFORM postgres:18.7-trixie@sha256:5bf055c7e002b432aea71501b03b09c53097f68e4456a87529efb48637fae579 AS packages
ARG TARGETARCH
# renovate: datasource=deb depName=pgbackrest registryUrl=https://apt.postgresql.org/pub/repos/apt?suite=trixie-pgdg&components=main&binaryArch=amd64
ARG PGBACKREST_VERSION=2.59.3-1.pgdg13+1
# Fingerprint of the signing key of apt.postgresql.org (https://www.postgresql.org/download/linux/debian/).
ARG PGDG_FINGERPRINT=B97B0AFCAA1A47F044F244A07FCC7D46ACCC4CF8
COPY --chmod=0555 services/server/images/bothy-postgres/check-pgbackrest-version.sh /usr/local/bin/
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
# DS-0017 expects "apt-get install" after "apt-get update"; this stage downloads the packages of the
# target architecture with "apt-get download" and never installs into a final image layer.
# trivy:ignore:DS-0017
RUN set -eu; \
    keyring=/usr/local/share/keyrings/postgres.gpg.asc; \
    grep -q "signed-by=$keyring" /etc/apt/sources.list.d/pgdg.list \
      || { echo "the PGDG source of the base image no longer uses $keyring" >&2; exit 1; }; \
    primaries=$(gpg --show-keys --with-colons "$keyring" | awk -F: '$1 == "pub" { want = 1; next } want && $1 == "fpr" { print $10; want = 0 }'); \
    [ "$primaries" = "$PGDG_FINGERPRINT" ] \
      || { echo "PGDG keyring holds $primaries, want exactly $PGDG_FINGERPRINT" >&2; exit 1; }; \
    check-pgbackrest-version.sh --reported "pgBackRest ${PGBACKREST_VERSION%%-*}"; \
    # The archive answers only over https; the certificates are for the transport, the packages are
    # verified by the signature of the repository.
    apt-get update -qq; \
    apt-get install -y -qq --no-install-recommends ca-certificates >/dev/null; \
    echo "deb [ signed-by=$keyring ] https://apt-archive.postgresql.org/pub/repos/apt trixie-pgdg-archive main" \
      > /etc/apt/sources.list.d/pgdg-archive.list; \
    dpkg --add-architecture "$TARGETARCH"; \
    apt-get update -qq; \
    mkdir /debs; cd /debs; \
    apt-get download -qq "pgbackrest:$TARGETARCH=$PGBACKREST_VERSION" "libssh2-1t64:$TARGETARCH"; \
    for deb in ./*.deb; do \
      [ "$(dpkg-deb --field "$deb" Architecture)" = "$TARGETARCH" ] || { echo "$deb is not for $TARGETARCH" >&2; exit 1; }; \
      dpkg-deb --extract "$deb" /rootfs; \
      # The package database of distroless-style images, so image scanners see both packages.
      mkdir -p /rootfs/var/lib/dpkg/status.d; \
      { dpkg-deb --field "$deb"; echo "Status: install ok installed"; } > "/rootfs/var/lib/dpkg/status.d/$(dpkg-deb --field "$deb" Package)"; \
    done; \
    [ "$(dpkg-deb --field pgbackrest_*.deb Version)" = "$PGBACKREST_VERSION" ]; \
    # Only /usr is copied (plus the package records): /lib and /bin are symbolic links in the base
    # image, so a package file below them would be lost; /etc holds only a sample configuration.
    extra=$(find /rootfs -mindepth 1 -maxdepth 1 ! -name usr ! -name etc ! -name var); \
    [ -z "$extra" ] || { echo "unexpected top-level paths in the packages: $extra" >&2; exit 1; }; \
    # The copyright file of each package is its license notice, which a binary distribution must
    # carry (MIT for pgBackRest, BSD-3-Clause for libssh2): it stays, the rest of the
    # documentation goes.
    for pkg in pgbackrest libssh2-1t64; do \
      [ -s "/rootfs/usr/share/doc/$pkg/copyright" ] || { echo "the package $pkg ships no copyright file" >&2; exit 1; }; \
      install -D -m 0644 "/rootfs/usr/share/doc/$pkg/copyright" "/keep/doc/$pkg/copyright"; \
    done; \
    rm -rf /rootfs/usr/share/doc /rootfs/usr/share/man /rootfs/usr/share/lintian; \
    mv /keep/doc /rootfs/usr/share/doc; \
    # Directories of pgBackRest owned by the user postgres of the base image (uid and gid 999): the
    # repository and the log. A named volume mounted on /var/lib/pgbackrest takes owner and mode
    # from here on first use. The configuration the entry point writes lives in /tmp, and
    # /etc/pgbackrest is a link owned by root to it, so no copied path below /etc is writable by
    # the user (docs/DECISIONS.md D-M7-01-9).
    # bothy-backupd writes its scratch files (the pg_dump file of a logical run) below
    # /var/lib/bothy-backup, the volume backup-scratch (brief M7-02).
    mkdir -p /owned/var/lib/pgbackrest /owned/var/log/pgbackrest /owned/var/lib/bothy-backup /link/etc; \
    ln -s /tmp/bothy-pgbackrest /link/etc/pgbackrest

# restic (BSD-2-Clause) for the logical and the object backup (docs/spec/16-operations.md 8.1,
# brief M7-02), cross compiled from the source of its release tag like gosu above: the newest
# release binary is built with a Go and a golang.org/x/net that the image scan of images.yml and
# of the release reports (docs/decisions.d/IMAGES-SCAN-2026-12-25.md). The source is pinned by the
# commit of the release tag and verified by the Go module checksum database; restic's own go.mod
# and go.sum choose every dependency except golang.org/x/net, which RESTIC_XNET_VERSION raises with
# the golang.org/x modules that version requires (the build fails once restic itself requires that
# version or a newer one; then the argument goes).
# The build fails when the source names another version than RESTIC_VERSION. An update changes
# RESTIC_VERSION and RESTIC_COMMIT together: Renovate raises only the version, so the build fails
# until a maintainer raises the commit in the same pull request. The build tag is the one of the
# release build without selfupdate, which would replace this binary by the release binary.
# The binary gets the file capability cap_dac_read_search (restic's documented way to back up as a
# user that does not own the files): the volume files belongs to the server's user 65532 with mode
# 0700, and the service backup runs as 999 with cap_add DAC_READ_SEARCH (infra/compose/compose.yaml);
# without that capability in the container the kernel refuses to start restic
# (docs/decisions.d/M7-02.md D-M7-02-10).
FROM --platform=$BUILDPLATFORM golang:1.27.5-trixie@sha256:0927a69e8e51ee2a7c8a9eebd81faf0dc9b363f3192a7e84f8c9b41635565f3c AS restic
ARG TARGETOS TARGETARCH
# renovate: datasource=github-releases depName=restic/restic
ARG RESTIC_VERSION=0.20.0
ARG RESTIC_COMMIT=9c88ff768f10c192dc6a87619a65a16374080e33
# renovate: datasource=go depName=golang.org/x/net
ARG RESTIC_XNET_VERSION=0.65.0
WORKDIR /src/restic
# Only setcap is installed; this stage never ends in a final image layer.
RUN set -eu; \
    apt-get update -qq; \
    apt-get install -y -qq --no-install-recommends libcap2-bin >/dev/null
# A transient error of the module proxy is retried (docs/DECISIONS.md PL/33).
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    set -eu; export GOTOOLCHAIN=local CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH; \
    for attempt in 1 2 3; do \
      go mod download "github.com/restic/restic@$RESTIC_COMMIT" && break; \
      [ "$attempt" = 3 ] && exit 1; \
      echo "go mod download restic failed (attempt $attempt of 3), retrying" >&2; sleep 10; \
    done; \
    dir="$(go list -m -f '{{.Dir}}' "github.com/restic/restic@$RESTIC_COMMIT")"; \
    cp -R "$dir/." .; chmod -R u+w .; \
    grep -q "^const Version = \"$RESTIC_VERSION\"$" internal/global/global.go \
      || { echo "restic at $RESTIC_COMMIT is not version $RESTIC_VERSION" >&2; exit 1; }; \
    own="$(go list -m -f '{{.Version}}' golang.org/x/net)"; \
    [ "$(printf '%s\n' "$own" "v$RESTIC_XNET_VERSION" | sort -V | tail -n 1)" != "$own" ] \
      || { echo "restic requires golang.org/x/net $own itself: drop RESTIC_XNET_VERSION" >&2; exit 1; }; \
    for attempt in 1 2 3; do \
      go get "golang.org/x/net@v$RESTIC_XNET_VERSION" ./cmd/restic && break; \
      [ "$attempt" = 3 ] && exit 1; \
      echo "go get golang.org/x/net failed (attempt $attempt of 3), retrying" >&2; sleep 10; \
    done; \
    install -D -m 0444 LICENSE /out/doc/restic/LICENSE; \
    go build -trimpath -buildvcs=false -tags disable_grpc_modules -ldflags "-s -w" -o /out/restic ./cmd/restic; \
    chmod 0555 /out/restic; \
    setcap cap_dac_read_search=+ep /out/restic; \
    getcap /out/restic | grep -q cap_dac_read_search

FROM postgres:18.7-trixie@sha256:5bf055c7e002b432aea71501b03b09c53097f68e4456a87529efb48637fae579
ARG VERSION REVISION
ARG SOURCE_URL=https://github.com/OWNER/bothy
# The label licenses names the license of the project's own content (bothy-backupd and the scripts), as
# 18 "Server images" rule 6 defines it. The image also redistributes the base image (PostgreSQL
# under the PostgreSQL License, Debian packages under their own licenses, GPL and LGPL among
# them), pgBackRest, libssh2, restic and gosu; their license texts stay below /usr/share/doc, and the
# README names where the sources of the base image are.
LABEL org.opencontainers.image.title="bothy-postgres" \
      org.opencontainers.image.source="${SOURCE_URL}" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="docker.io/library/postgres:18.7-trixie"
COPY --from=packages /rootfs/usr/ /usr/
COPY --from=packages /rootfs/var/lib/dpkg/status.d/ /var/lib/dpkg/status.d/
COPY --from=packages --chown=999:999 --chmod=0750 /owned/var/lib/pgbackrest /var/lib/pgbackrest
COPY --from=packages --chown=999:999 --chmod=0750 /owned/var/log/pgbackrest /var/log/pgbackrest
COPY --from=packages /link/etc/ /etc/
COPY --from=packages --chown=999:999 --chmod=0700 /owned/var/lib/bothy-backup /var/lib/bothy-backup
COPY --from=build --chown=0:0 --chmod=0555 /out/bothy-backupd /usr/local/bin/bothy-backupd
COPY --from=restic --chown=0:0 --chmod=0555 /out/restic /usr/local/bin/restic
COPY --from=restic --chown=0:0 /out/doc/ /usr/share/doc/
COPY --from=gosu --chown=0:0 --chmod=0755 /out/gosu /usr/local/bin/gosu
COPY --from=gosu --chown=0:0 /out/doc/ /usr/share/doc/
COPY --chown=0:0 --chmod=0555 services/server/images/bothy-postgres/check-pgbackrest-version.sh /usr/local/bin/check-pgbackrest-version.sh
COPY --chown=0:0 --chmod=0555 services/server/images/bothy-postgres/entrypoint.sh /usr/local/bin/bothy-postgres-entrypoint
# Numeric, so runtimes that enforce "run as non-root" can verify it: the user postgres of the base
# image. Every role runs as this user; the entry point never needs root.
USER 999:999
ENTRYPOINT ["bothy-postgres-entrypoint"]
CMD ["postgres"]
