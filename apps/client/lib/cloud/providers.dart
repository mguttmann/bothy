// SPDX-License-Identifier: Apache-2.0

/// The area Cloud as providers (docs/spec/28-cloud-agents.md 18): the port of the signed-in
/// instance, whether the area shows at all, and the title of a chat a cloud session names.
///
/// The data itself lives in the open page only (`CloudPolled`): nothing is stored on the device.
library;

import 'dart:async';

import 'package:riverpod_annotation/riverpod_annotation.dart';

import '../app/providers/person.dart' show askAgainWhenLive, isOwnerProvider;
import '../app/providers/session.dart';
import '../sidebar/providers.dart' show storedThreadProvider;
import 'cloud_api.dart';

part 'providers.g.dart';

/// The port of the signed-in instance, or null before the login; tests override it.
@Riverpod(keepAlive: true)
CloudPort? cloudPort(Ref ref) {
  final services = ref.watch(signedInServicesProvider);
  return services == null
      ? null
      : ApiCloudPort(services.auth.api, newIdempotencyKey: services.ids.next);
}

/// Whether the signed-in person gets the area Cloud: an owner whose server answers
/// `getCloudSettings`. A person who is no owner sends no request; a server before stage CA
/// answers `404` and the area stays away without an error. A read that failed is asked again
/// when the connection is live again ([askAgainWhenLive]).
@Riverpod(keepAlive: true)
Future<bool> cloudAvailable(Ref ref) async {
  final port = ref.watch(cloudPortProvider);
  final engine = ref.watch(syncEngineProvider);
  final owner = ref.watch(isOwnerProvider.future);
  if (port == null || engine == null || !await owner) return false;
  return askAgainWhenLive(ref, engine, port.settings);
}

/// The title of the chat [threadId]: from this device, else from the server; null when the
/// person cannot read it or the server did not answer.
@riverpod
Future<String?> cloudChatTitle(Ref ref, String threadId) async {
  final services = ref.watch(signedInServicesProvider);
  final stored = await ref.watch(storedThreadProvider(threadId).future);
  if (stored != null) return stored.title;
  if (services == null) return null;
  try {
    return (await services.auth.api.getThreadsApi().getThread(
      threadId: threadId,
    )).data?.title;
  } on Object {
    return null;
  }
}
