// SPDX-License-Identifier: Apache-2.0

/// The clock of the sources: real time in the apps; tests and the harness use the fake clock of
/// `package:bothy_viz/testing.dart`.
library;

import 'dart:async';

/// A timer of a [VizClock]; [cancel] stops it before it fires.
abstract interface class VizTimer {
  /// Stops the timer; a fired or cancelled timer ignores the call.
  void cancel();
}

/// Time and one-shot timers, injected into every source so that the stale rule behaves the
/// same in every implementation and in tests (docs/spec/25-visualization.md 5.1).
abstract interface class VizClock {
  /// The current time.
  DateTime now();

  /// Calls [callback] once after [delay].
  VizTimer schedule(Duration delay, void Function() callback);
}

/// The clock of the apps: `DateTime.now` and `dart:async` timers.
final class SystemVizClock implements VizClock {
  /// Creates the clock.
  const SystemVizClock();

  @override
  DateTime now() => DateTime.now();

  @override
  VizTimer schedule(Duration delay, void Function() callback) =>
      _SystemTimer(Timer(delay, callback));
}

final class _SystemTimer implements VizTimer {
  _SystemTimer(this._timer);

  final Timer _timer;

  @override
  void cancel() => _timer.cancel();
}
