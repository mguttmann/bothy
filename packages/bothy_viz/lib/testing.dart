// SPDX-License-Identifier: Apache-2.0

/// Test support of `bothy_viz`: the fixture sources, the fake clock and the fixture reader
/// (docs/spec/25-visualization.md 7.1).
///
/// * [FixtureLiveFrameSource] and [FixtureStatsQuerySource] implement the two ports from the
///   fixtures of `fixtures/`, on a [FakeVizClock] that moves only through `advance`.
/// * [VizFixtures] decodes a fixture with the generated serializers; [embeddedVizFixtures]
///   holds the texts of the fixtures that tests on a device read without a file system.
///
/// Only `test/` and `integration_test/` folders and the harness import this library (rule 10
/// of docs/spec/15-client-architecture.md 3.1, `tools/arch-check`), so the apps never ship
/// it; the fixture files are no assets of `bothy_viz` either, only of the harness.
library;

export 'src/testing/embedded_fixtures.g.dart';
export 'src/testing/fake_viz_clock.dart';
export 'src/testing/fixture_sources.dart';
export 'src/testing/viz_fixtures.dart';
