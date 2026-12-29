// SPDX-License-Identifier: Apache-2.0

/// Reads the data of one page of the area Cloud while the page is visible
/// (docs/spec/28-cloud-agents.md 18). There is no event for this data.
library;

import 'dart:async';

import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show AppConfigValues;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../app/api_failure.dart';
import '../app/providers/ports.dart';

/// The pause before the next read after [failures] failed ones in a row: [interval], doubled
/// per failure up to [max].
///
/// Example: with 30 s and at most 5 min, the third failure waits 4 min.
Duration cloudPollPause(int failures, Duration interval, Duration max) {
  var pause = interval;
  for (var i = 0; i < failures && pause < max; i++) {
    pause *= 2;
  }
  return failures > 0 && pause > max ? max : pause;
}

/// Loads with [load] at once and then every `client.cloud_poll_interval`, and shows the answer
/// with [builder]; its second argument reads again now.
///
/// It reads only while the page is visible: not below another page of the phone (whose tickers
/// are off) and not while the app is hidden; it reads at once when the page comes back. While
/// reads fail the pause doubles up to `client.cloud_poll_backoff_max`, and the last answer stays
/// with a note. A read that is overtaken by a newer one is dropped.
class CloudPolled<T extends Object> extends ConsumerStatefulWidget {
  /// Creates the reader.
  const CloudPolled({
    super.key,
    required this.load,
    required this.builder,
    this.quick,
  });

  /// Reads the data of the page.
  final Future<T> Function() load;

  /// Whether the next read after this answer comes after `client.cloud_task_poll_interval`.
  final bool Function(T data)? quick;

  /// Shows the data.
  final Widget Function(
    BuildContext context,
    T data,
    Future<void> Function() refresh,
  )
  builder;

  @override
  ConsumerState<CloudPolled<T>> createState() => _CloudPolledState<T>();
}

class _CloudPolledState<T extends Object>
    extends ConsumerState<CloudPolled<T>> {
  late final AppLifecycleListener _lifecycle = AppLifecycleListener(
    onHide: () => _see(app: false),
    onShow: () => _see(app: true),
  );
  Timer? _timer;
  bool _appVisible = true;
  bool _pageVisible = false;
  bool _reading = false;
  int _run = 0;
  int _failures = 0;
  T? _data;
  Object? _error;

  bool get _visible => _appVisible && _pageVisible;

  @override
  void initState() {
    super.initState();
    _lifecycle;
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _see(page: TickerMode.valuesOf(context).enabled);
  }

  @override
  void dispose() {
    _run++;
    _timer?.cancel();
    _lifecycle.dispose();
    super.dispose();
  }

  void _see({bool? app, bool? page}) {
    final before = _visible;
    _appVisible = app ?? _appVisible;
    _pageVisible = page ?? _pageVisible;
    if (_visible == before) return;
    if (_visible) {
      _failures = 0;
      unawaited(_read());
    } else {
      _run++;
      _reading = false;
      _timer?.cancel();
    }
  }

  Future<void> _read() async {
    _timer?.cancel();
    final run = ++_run;
    _reading = true;
    T? data;
    Object? error;
    try {
      data = await widget.load();
    } on Object catch (e) {
      error = e;
    }
    if (!mounted || run != _run) return;
    setState(() {
      _reading = false;
      _error = error;
      _data = data ?? _data;
      _failures = error == null ? 0 : _failures + 1;
    });
    final config = ref.read(appConfigProvider);
    final last = _data;
    final quick = last != null && (widget.quick?.call(last) ?? false);
    _timer = Timer(
      cloudPollPause(
        _failures,
        quick ? config.cloudTaskPollInterval : config.cloudPollInterval,
        config.cloudPollBackoffMax,
      ),
      () => unawaited(_read()),
    );
  }

  Future<void> _refresh() async {
    if (!mounted) return;
    final read = _read();
    setState(() {});
    await read;
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final data = _data;
    final error = _error;
    if (data == null && error == null) {
      return const Padding(
        key: ValueKey('cloud.loading'),
        padding: EdgeInsets.all(DsSpace.s24),
        child: Center(child: CircularProgressIndicator()),
      );
    }
    final failure = error == null
        ? null
        : apiFailureText(l, apiFailureOrInternal(error));
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (failure != null)
          Padding(
            key: const ValueKey('cloud.failure'),
            padding: const EdgeInsets.only(bottom: DsSpace.s12),
            child: DsBanner(
              tone: DsTone.warning,
              text: data == null ? failure : l.cloudStale(failure),
              actionLabel: _reading ? null : l.cloudRefresh,
              onAction: _reading ? null : () => unawaited(_refresh()),
            ),
          ),
        if (data != null) widget.builder(context, data, _refresh),
      ],
    );
  }
}
