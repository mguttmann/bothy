// SPDX-License-Identifier: Apache-2.0

/// The port of the statistics queries and the run history (docs/spec/25-visualization.md 5,
/// 6.7, 7.1).
library;

import 'package:api_client/api_client.dart' as api;

/// One typed call per query operation of `docs/api/openapi.yaml`.
///
/// Every call returns the generated type of the operation or throws the [api.ApiProblem] of
/// the failed request (M4-02); the views map `forbidden`, `not_found`, `feature_disabled` and
/// `rate_limited` to their messages (25 11). The apps implement it with the generated client,
/// the tests and the harness with `FixtureStatsQuerySource` (`package:bothy_viz/testing.dart`).
///
/// ```dart
/// final report = await source.slo();
/// ```
abstract interface class StatsQuerySource {
  /// `getStatsLive`: the current frame of [spaceId] or of the instance.
  Future<api.StatsLiveFrame> live({String? spaceId});

  /// `getStatsTimeline`: runs and minute counts from [from] to [to].
  Future<api.StatsTimeline> timeline({
    required DateTime from,
    required DateTime to,
    String? spaceId,
    List<api.StatsMetric>? metrics,
  });

  /// `getStatsSlo`: the SLO report of the own measurement.
  Future<api.StatsSloReport> slo();

  /// `getStatsBackends`: the backend report from [from] to [to].
  Future<api.StatsBackendReport> backends({
    required DateTime from,
    required DateTime to,
    String? spaceId,
  });

  /// `getUsageStats`.
  Future<api.StatsSeries> usage({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
  });

  /// `getRunStats`.
  Future<api.StatsSeries> runs({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
    String? agentId,
  });

  /// `getErrorStats`.
  Future<api.StatsSeries> errors({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
  });

  /// `listRunHistory`: one page of the finished runs, newest end first, of [spaceId] or of
  /// every space, optionally of one end [state] (`completed`, `failed`, `cancelled`), after
  /// [cursor] (25 6.7).
  Future<api.RunHistoryPage> runHistory({
    String? spaceId,
    String? state,
    String? cursor,
    int? limit,
  });

  /// `getRun`: the run document of [runId] with every step, for the detail of the run
  /// history (25 6.7).
  Future<api.Run> run(String runId);

  /// `getCostStats`; [currency] picks one currency of a range with several, which the server
  /// refuses without it (`validation_failed` with `currency_required`).
  Future<api.CostSeries> costs({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? groupBy,
    String? spaceId,
    String? agentId,
    String? currency,
  });
}

/// The currencies a refusal of `getCostStats` names: a `validation_failed` whose
/// `errors[].code` is `currency_required` lists the currencies of the range in its detail
/// ("the currencies found in `detail`"); empty for any other error.
///
/// ```dart
/// vizRequiredCurrencies(problem); // ['EUR', 'USD']
/// ```
List<String> vizRequiredCurrencies(Object error) {
  if (error is! api.ApiProblem) return const [];
  final field = error.errors
      .where((e) => e.code == 'currency_required')
      .firstOrNull;
  if (field == null) return const [];
  final text = field.detail ?? error.detail ?? '';
  return <String>{
    for (final m in RegExp(r'\b[A-Z]{3}\b').allMatches(text)) m.group(0)!,
  }.toList();
}
