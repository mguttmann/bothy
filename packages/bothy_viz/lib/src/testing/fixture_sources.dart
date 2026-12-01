// SPDX-License-Identifier: Apache-2.0

/// Fixture implementations of the two ports, for tests and the harness.
library;

import 'package:api_client/api_client.dart' as api;

import '../sources/live_frame_source.dart';
import '../sources/stats_query_source.dart';
import '../sources/viz_clock.dart';
import 'fake_viz_clock.dart';
import 'viz_fixtures.dart';

/// One frame of a replay: `frame` arrives `after` the previous one (the first after start).
typedef ReplayStep = ({Duration after, api.StatsLiveFrame frame});

/// A [LiveFrameSource] that replays frames on its clock, without a server.
///
/// [start] schedules the [steps] one after the other on [clock]; with [loop] the replay starts
/// again after the last frame. [simulateError] emits an error event as a server would. With a
/// [FakeVizClock] the harness drives the replay through its time-lapse and the tests through
/// `advance`.
final class FixtureLiveFrameSource extends LiveFrameSourceBase {
  /// Creates the source with the replay [steps].
  FixtureLiveFrameSource({
    required super.clock,
    required super.staleAfter,
    required this.steps,
    this.loop = false,
    super.names,
  });

  /// The frames of the replay.
  final List<ReplayStep> steps;

  /// Starts the replay again after the last frame.
  final bool loop;

  VizTimer? _next;

  /// The space of the last [start]; `null` for the instance.
  String? spaceId;

  @override
  void onStart(String? spaceId) {
    this.spaceId = spaceId;
    _schedule(0);
  }

  @override
  void onStop() {
    _next?.cancel();
    _next = null;
  }

  void _schedule(int index) {
    _next?.cancel();
    if (steps.isEmpty) return;
    if (index >= steps.length) {
      if (!loop) return;
      index = 0;
    }
    final step = steps[index];
    _next = clock.schedule(step.after, () {
      emitFrame(step.frame);
      _schedule(index + 1);
    });
  }

  /// Emits the error [code] (for example `forbidden`), as a failed request of the stream would.
  void simulateError(String code) => emitError(code);
}

/// A [StatsQuerySource] that answers from the fixtures of `fixtures/`.
///
/// [state] picks the fixture state of every answer (`normal`, `empty`, `no_cost_permission`
/// and so on) where a file for it exists, else `normal`; [failWith] makes every call throw
/// the problem instead, as a server would answer with it, and [failOn] does so for single
/// operations (`slo`, `costs` and so on, the method names). In the state
/// `no_cost_permission` `getCostStats` answers `forbidden`, as the server does without
/// `cost.read.aggregate`; with several [costCurrencies] it answers `currency_required` until a
/// currency is asked for. `timeline` keeps only the buckets of the requested `metrics`, as the
/// server filters them, and `usage` in weeks or months answers `StatsSeries.usage.week.json`,
/// the only answer with `active_people`; the other filter parameters are accepted and
/// ignored: a fixture is one answer. [calls] records the name of every call, [rangeQueries]
/// the parameters of the queries over a range.
final class FixtureStatsQuerySource implements StatsQuerySource {
  /// Creates the source on [fixtures].
  FixtureStatsQuerySource(
    this.fixtures, {
    this.state = 'normal',
    this.available = const {},
  });

  /// The fixture loader.
  final VizFixtures fixtures;

  /// The state to answer with.
  String state;

  /// File names that exist, to fall back to `normal` for a state without a file; empty means
  /// "use [state] for every schema".
  final Set<String> available;

  /// When set, every call throws this problem.
  api.ApiProblem? failWith;

  /// Problems per operation name, for example `{'slo': forbidden}`.
  final Map<String, api.ApiProblem> failOn = {};

  /// The operation names of every call, in order.
  final List<String> calls = [];

  /// The currencies of the costs of the range. With more than one, `getCostStats` without a
  /// currency answers `validation_failed` with `currency_required` and names them, as the
  /// server does for a range with costs in several currencies.
  List<String> costCurrencies = const [];

  /// The parameters of every `usage`, `runs`, `errors` and `costs` call, in order.
  final List<
    ({
      String operation,
      DateTime from,
      DateTime to,
      api.StatsGranularity? granularity,
      String? spaceId,
      String? currency,
    })
  >
  rangeQueries = [];

  void _record(
    String operation,
    DateTime from,
    DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId, [
    String? currency,
  ]) => rangeQueries.add((
    operation: operation,
    from: from,
    to: to,
    granularity: granularity,
    spaceId: spaceId,
    currency: currency,
  ));

  String _pick(String prefix) {
    final exists =
        available.isEmpty || available.contains('$prefix.$state.json');
    return exists ? state : 'normal';
  }

  Future<T> _answer<T>(String operation, Future<T> Function() load) async {
    calls.add(operation);
    final problem = failWith ?? failOn[operation];
    if (problem != null) throw problem;
    return load();
  }

  @override
  Future<api.StatsLiveFrame> live({String? spaceId}) =>
      _answer('live', () => fixtures.liveFrame(_pick('StatsLiveFrame')));

  @override
  Future<api.StatsTimeline> timeline({
    required DateTime from,
    required DateTime to,
    String? spaceId,
    List<api.StatsMetric>? metrics,
  }) => _answer('timeline', () async {
    final timeline = await fixtures.timeline(_pick('StatsTimeline'));
    if (metrics == null) return timeline;
    return timeline.rebuild(
      (b) => b.buckets.where((bucket) => metrics.contains(bucket.metric)),
    );
  });

  @override
  Future<api.StatsSloReport> slo() =>
      _answer('slo', () => fixtures.sloReport(_pick('StatsSloReport')));

  @override
  Future<api.StatsBackendReport> backends({
    required DateTime from,
    required DateTime to,
    String? spaceId,
  }) => _answer(
    'backends',
    () => fixtures.backendReport(_pick('StatsBackendReport')),
  );

  @override
  Future<api.StatsSeries> usage({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
  }) {
    _record('usage', from, to, granularity, spaceId);
    final people =
        granularity == api.StatsGranularity.week ||
        granularity == api.StatsGranularity.month;
    return _series('usage', state: people ? 'week' : null);
  }

  @override
  Future<api.StatsSeries> runs({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
    String? agentId,
  }) {
    _record('runs', from, to, granularity, spaceId);
    return _series('runs');
  }

  @override
  Future<api.StatsSeries> errors({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? spaceId,
  }) {
    _record('errors', from, to, granularity, spaceId);
    return _series('errors');
  }

  @override
  Future<api.CostSeries> costs({
    required DateTime from,
    required DateTime to,
    api.StatsGranularity? granularity,
    String? groupBy,
    String? spaceId,
    String? agentId,
    String? currency,
  }) {
    _record('costs', from, to, granularity, spaceId, currency);
    return _answer('costs', () {
      if (state == 'no_cost_permission') {
        throw const api.ApiProblem(status: 403, code: 'forbidden');
      }
      if (currency == null && costCurrencies.length > 1) {
        final detail =
            'The range has costs in several currencies: '
            '${costCurrencies.join(', ')}.';
        throw api.ApiProblem(
          status: 400,
          code: 'validation_failed',
          detail: detail,
          errors: [
            api.ProblemFieldError(
              pointer: '/currency',
              code: 'currency_required',
              detail: detail,
            ),
          ],
        );
      }
      return fixtures.costSeries(_pick('CostSeries'));
    });
  }

  /// The run history answers `RunHistoryPage.<state>.json` for the first page and an empty
  /// last page for a [cursor]; [state] and [spaceId] are recorded in [historyQueries].
  @override
  Future<api.RunHistoryPage> runHistory({
    String? spaceId,
    String? state,
    String? cursor,
    int? limit,
  }) => _answer('runHistory', () async {
    historyQueries.add((spaceId: spaceId, state: state, cursor: cursor));
    if (cursor != null) return fixtures.runHistoryPage('empty');
    final page = await fixtures.runHistoryPage(_pick('RunHistoryPage'));
    if (state == null) return page;
    return page.rebuild(
      (b) => b
        ..items.where((e) => e.state.name == state)
        ..nextCursor = null,
    );
  });

  /// The run document of the detail: `Run.finished.json` with the ID of [runId].
  @override
  Future<api.Run> run(String runId) => _answer('run', () async {
    final run = await fixtures.run('finished');
    return run.rebuild((b) => b.id = runId);
  });

  /// The filters of every [runHistory] call, in order.
  final List<({String? spaceId, String? state, String? cursor})>
  historyQueries = [];

  /// `StatsSeries.<query>.<state>.json`, with [state] instead of the state of the source when
  /// given; the state `empty` is shared by every query.
  Future<api.StatsSeries> _series(String query, {String? state}) =>
      _answer(query, () {
        if (this.state == 'empty') return fixtures.series('empty');
        final pick = state ?? _pick('StatsSeries.$query');
        return fixtures.series(pick, query: query);
      });
}
