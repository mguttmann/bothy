// SPDX-License-Identifier: Apache-2.0

/// The fake clock of tests and the harness.
library;

import '../sources/viz_clock.dart';

/// A clock that moves only through [advance]: tests and the time-lapse of the harness.
///
/// ```dart
/// final clock = FakeVizClock(DateTime.utc(2026, 10, 15, 10));
/// clock.schedule(const Duration(seconds: 5), () => print('stale'));
/// clock.advance(const Duration(seconds: 5)); // prints stale
/// ```
final class FakeVizClock implements VizClock {
  /// Creates the clock at [start].
  FakeVizClock(DateTime start) : _now = start;

  DateTime _now;
  final List<_FakeTimer> _timers = [];
  int _sequence = 0;

  @override
  DateTime now() => _now;

  @override
  VizTimer schedule(Duration delay, void Function() callback) {
    final timer = _FakeTimer(_now.add(delay), _sequence++, callback, this);
    _timers.add(timer);
    return timer;
  }

  /// Moves the time forward by [by] and fires every timer due on the way, in time order (the
  /// order of scheduling for equal times); a timer scheduled by a callback fires too when it
  /// falls inside the step. Throws an [ArgumentError] for a negative [by].
  void advance(Duration by) {
    if (by.isNegative) {
      throw ArgumentError.value(by, 'by', 'must not be negative');
    }
    final end = _now.add(by);
    while (true) {
      final due = _timers.where((t) => !t.at.isAfter(end)).toList()
        ..sort((a, b) {
          final byTime = a.at.compareTo(b.at);
          return byTime != 0 ? byTime : a.sequence.compareTo(b.sequence);
        });
      if (due.isEmpty) break;
      final next = due.first;
      _timers.remove(next);
      if (next.at.isAfter(_now)) _now = next.at;
      next.callback();
    }
    _now = end;
  }

  /// Number of timers that have not fired and are not cancelled.
  int get pendingTimers => _timers.length;
}

final class _FakeTimer implements VizTimer {
  _FakeTimer(this.at, this.sequence, this.callback, this._clock);

  final DateTime at;
  final int sequence;
  final void Function() callback;
  final FakeVizClock _clock;

  @override
  void cancel() => _clock._timers.remove(this);
}
