// SPDX-License-Identifier: Apache-2.0

/// One canonical JSON text of a value, for comparing content regardless of key order (audit
/// finding admin-ui-agents-apps-hosts-17: the helper was written twice).
library;

import 'dart:convert';

/// [value] as JSON with the keys of every object sorted and every number as a double, so two
/// values with the same content give the same text (`1` and `1.0` alike).
///
/// Example: `canonicalJson({'b': 1, 'a': [2]}) == '{"a":[2.0],"b":1.0}'`.
String canonicalJson(Object? value) {
  if (value is Map) {
    final keys = [for (final k in value.keys) '$k']..sort();
    return '{${[for (final k in keys) '${jsonEncode(k)}:${canonicalJson(value[k])}'].join(',')}}';
  }
  if (value is List) return '[${value.map(canonicalJson).join(',')}]';
  if (value is num) return jsonEncode(value.toDouble());
  return jsonEncode(value);
}
