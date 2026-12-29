// SPDX-License-Identifier: Apache-2.0

/// The projects of the area Cloud (docs/spec/28-cloud-agents.md 16, 21.5): cloud or local per
/// project with its origin and reason; a tap opens the switch.
library;

import 'dart:async';

import 'package:api_client/api_client.dart' hide Channel, ChannelKind, Space;
import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart' show Channel, ChannelKind, Space;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:l10n/l10n.dart';

import '../sidebar/providers.dart'
    show spaceChannelsProvider, storedSpacesProvider;
import 'cloud_api.dart';
import 'cloud_place_dialog.dart';
import 'cloud_polled.dart';
import 'cloud_widgets.dart';

typedef _Data = ({CloudPlaceValue defaultPlace, List<CloudPlaceSetting> items});

/// The projects over [port]: the channels of this device with the switches of the server.
class CloudProjectsView extends ConsumerWidget {
  /// Creates the list.
  const CloudProjectsView({super.key, required this.port});

  /// The server.
  final CloudPort port;

  @override
  Widget build(BuildContext context, WidgetRef ref) => CloudPolled<_Data>(
    load: port.places,
    builder: (context, data, refresh) => _body(context, ref, data, refresh),
  );

  Widget _body(
    BuildContext context,
    WidgetRef ref,
    _Data data,
    Future<void> Function() refresh,
  ) {
    final l = AppLocalizations.of(context);
    final own = {for (final p in data.items) ?p.channelId: p};
    final projects = <Widget>[];
    final others = <Widget>[];
    Widget row(String id, String name, {String? space}) => _PlaceCard(
      key: ValueKey('cloud.place.$id'),
      title: Text(
        name,
        style: dsTextStyle(DsType.bodyStrong)
            .copyWith(color: context.dsColors.textPrimary),
      ),
      caption: space,
      place: own[id]?.place ?? data.defaultPlace,
      source: own[id] == null
          ? CloudPlaceSource.default_
          : CloudPlaceSource.channel,
      reason: own[id]?.reason,
      onTap: () => _open(context, CloudPlaceTarget.channel, id, refresh),
    );
    final known = <String>{};
    for (final space
        in ref.watch(storedSpacesProvider).value ?? const <Space>[]) {
      final channels =
          ref.watch(spaceChannelsProvider(space.id.value)).value ??
          const <Channel>[];
      for (final c in channels) {
        known.add(c.id.value);
        if (c.kind == ChannelKind.dm || c.archivedAt != null) continue;
        (c.kind == ChannelKind.forum && c.projectBound ? projects : others).add(
          row(c.id.value, dsIsolate(c.name), space: dsIsolate(space.name)),
        );
      }
    }
    others.addAll([
      for (final id in own.keys)
        if (!known.contains(id)) row(id, l.cloudChannelUnknown),
    ]);
    final chats = [
      for (final p in data.items)
        if (p.threadId case final id?)
          _PlaceCard(
            key: ValueKey('cloud.place.$id'),
            title: CloudChatTitle(threadId: id),
            place: p.place,
            source: CloudPlaceSource.thread,
            reason: p.reason,
            onTap: () => _open(context, CloudPlaceTarget.thread, id, refresh),
          ),
    ];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        CloudNote(l.cloudDefaultPlace(cloudPlaceLabel(l, data.defaultPlace))),
        CloudNote(l.cloudPlaceFromNext),
        const SizedBox(height: DsSpace.s12),
        if (projects.isEmpty) CloudNote(l.cloudProjectsNone),
        ...projects,
        if (chats.isNotEmpty) ...[
          CloudHeading(l.cloudChatsWithPlace),
          ...chats,
        ],
        if (others.isNotEmpty) ...[
          CloudHeading(l.cloudOtherChannels),
          ...others,
        ],
      ],
    );
  }

  void _open(
    BuildContext context,
    CloudPlaceTarget target,
    String id,
    Future<void> Function() refresh,
  ) => unawaited(
    showCloudPlaceDialog(context, port, target, id).then((changed) async {
      if (changed) await refresh();
    }),
  );
}

class _PlaceCard extends StatelessWidget {
  const _PlaceCard({
    super.key,
    required this.title,
    required this.place,
    required this.source,
    required this.reason,
    required this.onTap,
    this.caption,
  });

  final Widget title;
  final String? caption;
  final CloudPlaceValue place;
  final CloudPlaceSource source;
  final String? reason;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final why = reason;
    return CloudCard(
      onTap: onTap,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title,
          if (caption case final text?) CloudNote(text),
          Text(
            l.cloudPlaceLine(
              cloudPlaceLabel(l, place),
              cloudSourceLabel(l, source),
            ),
            style: dsTextStyle(DsType.body)
                .copyWith(color: context.dsColors.textPrimary),
          ),
          if (why != null) CloudNote(l.cloudPlaceReasonOf(dsIsolate(why))),
        ],
      ),
    );
  }
}
