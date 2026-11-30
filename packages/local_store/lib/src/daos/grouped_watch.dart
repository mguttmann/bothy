// SPDX-License-Identifier: Apache-2.0

/// One watched read for every channel at once (AUD-PKG-Q10, finding #1152): the sidebar and the
/// post lists read the threads and runs of all channels from one stream instead of one stream
/// per channel, so a write costs the same reads whatever the number of channels.
library;

/// Watches the stream of [trigger] and emits [load] grouped by [keyOf], in the order [load]
/// returns.
///
/// The first result is always emitted; a later result equal to the last one (same keys, equal
/// items in the same order) is dropped, and the list of a key whose items did not change is the
/// same object as before, so a reader of one key compares by identity. Each listener has its own
/// trigger stream and last result.
Stream<Map<K, List<V>>> watchGrouped<K, V>(
  Stream<Object?> Function() trigger,
  Future<List<V>> Function() load,
  K Function(V item) keyOf,
) => Stream.multi((controller) {
  Map<K, List<V>>? last;
  final sub = trigger()
      .asyncMap((_) => load())
      .listen(
        (items) {
          final grouped = <K, List<V>>{};
          for (final item in items) {
            (grouped[keyOf(item)] ??= []).add(item);
          }
          final next = reuseUnchanged(last, grouped);
          if (identical(next, last)) return;
          last = next;
          controller.add(next);
        },
        onError: controller.addError,
        onDone: controller.close,
      );
  controller
    ..onPause = sub.pause
    ..onResume = sub.resume
    ..onCancel = sub.cancel;
});

/// [next] with the lists of [previous] where they are equal, or [previous] itself when every
/// key and list is equal; null [previous] returns [next].
Map<K, List<V>> reuseUnchanged<K, V>(
  Map<K, List<V>>? previous,
  Map<K, List<V>> next,
) {
  if (previous == null) return next;
  var same = previous.length == next.length;
  final out = <K, List<V>>{};
  for (final MapEntry(:key, :value) in next.entries) {
    final before = previous[key];
    if (before != null && _equal(before, value)) {
      out[key] = before;
    } else {
      out[key] = value;
      same = false;
    }
  }
  return same ? previous : out;
}

bool _equal<V>(List<V> a, List<V> b) {
  if (a.length != b.length) return false;
  for (var i = 0; i < a.length; i++) {
    if (a[i] != b[i]) return false;
  }
  return true;
}
