// SPDX-License-Identifier: Apache-2.0

package pgtest

// Image is the PostgreSQL 18 image of the test containers, pinned by digest like the database of
// the local SonarQube (tools/sonarqube/compose.yaml), so every test run uses the same server.
// Renovate updates the tag and the digest through the custom manager in renovate.json, which
// reads the comment on the next line.
//
// renovate: datasource=docker depName=postgres
const Image = "postgres:18.7-trixie@sha256:64c8b0d31e4ab6ea665e8426ea406a94bf52de3c05b3a4a8bf713704eefa9328"
