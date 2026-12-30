// SPDX-License-Identifier: Apache-2.0

// CA-19, CA-20: the switch cloud, local or inherited (28 16, 21.5) in the menu of a channel and
// of a chat, for owners only, and the list of the projects.

import 'package:api_client/api_client.dart' show CloudPlaceValue;
import 'package:client/app/router.dart';
import 'package:client/cloud/cloud_page.dart';
import 'package:client/menus/channel_menu.dart';
import 'package:client/menus/thread_menu.dart';
import 'package:design_system/design_system.dart' show dsIsolate;
import 'package:domain/domain.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/column_host.dart';
import '../support/structure.dart';
import '../support/widgets.dart';
import 'support.dart';

const String rowText = 'the row';
final Finder entry = find.byKey(const ValueKey('menu.cloudPlace'));

/// The overrides without the ports, which [ColumnHost.pump] sets itself.
List<dynamic> overrides(MemoryCloud cloud, {bool available = true}) =>
    cloudOverrides(cloud, available: available).skip(1).toList();

void main() {
  final forum = channel(
    1,
    name: 'shop',
    kind: ChannelKind.forum,
  ).copyWith(projectBound: true);
  final text = channel(2, name: 'general');

  late MemoryCloud cloud;
  setUp(() => cloud = busyCloud());

  Future<ColumnHost> pump(
    WidgetTester tester,
    Widget child, {
    bool available = true,
    String platform = 'macos',
  }) async {
    final host = await ColumnHost.open(tester);
    await tester.runAsync(() async {
      await host.db.structureDao.upsertSpaceIfNewer(space(1, name: 'Team'));
      await host.db.structureDao.upsertChannelIfNewer(forum);
      await host.db.structureDao.upsertChannelIfNewer(text);
    });
    await host.pump(
      tester,
      child,
      platform: platform,
      overrides: overrides(cloud, available: available).cast(),
    );
    return host;
  }

  Future<void> openMenu(WidgetTester tester, String platform) async {
    if (platform == 'ios' || platform == 'android') {
      await tester.longPress(find.text(rowText));
    } else {
      await tester.tap(find.text(rowText), buttons: kSecondaryMouseButton);
    }
    await tester.pumpAndSettle();
  }

  for (final platform in ['macos', 'windows', 'ios', 'android']) {
    testWidgets('$platform: a channel goes local with a reason', (
      tester,
    ) async {
      cloud.current = wishes(place: CloudPlaceValue.cloud);
      final host = await pump(
        tester,
        ChannelMenu(channel: forum, child: const Text(rowText)),
        platform: platform,
      );
      await openMenu(tester, platform);
      await tester.ensureVisible(entry);
      await tester.tap(entry);
      await tester.pumpAndSettle();
      expect(find.text('Applies now: Cloud, from the default'), findsOneWidget);
      expect(find.byKey(const ValueKey('cloudPlace.reason')), findsNothing);
      await tester.tap(find.byKey(const ValueKey('cloudPlace.local')));
      await tester.pumpAndSettle();
      await tester.enterText(
        find.byKey(const ValueKey('cloudPlace.reason')),
        ' Needs the local network ',
      );
      await tester.tap(find.byKey(const ValueKey('cloudPlace.save')));
      await tester.pumpAndSettle();
      expect(find.byType(AlertDialog), findsNothing);
      final own = cloud.placeMap[forum.id.value]!;
      expect(own.place, CloudPlaceValue.local);
      expect(own.reason, 'Needs the local network');
      await host.dispose(tester);
    });
  }

  testWidgets('a chat has its own switch', (tester) async {
    final host = await pump(
      tester,
      ThreadMenu(
        thread: threadId(5),
        title: 'Release notes',
        channel: forum,
        child: const Text(rowText),
      ),
    );
    await openMenu(tester, 'macos');
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(find.text(en.cloudPlaceInheritThreadHint), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('cloudPlace.cloud')));
    await tester.tap(find.byKey(const ValueKey('cloudPlace.save')));
    await tester.pumpAndSettle();
    expect(cloud.placeMap[threadId(5).value]!.threadId, threadId(5).value);
    expect(cloud.placeMap[threadId(5).value]!.reason, isNull);
    await host.dispose(tester);
  });

  testWidgets('no entry for a person the area is not for', (tester) async {
    final host = await pump(
      tester,
      ChannelMenu(channel: forum, child: const Text(rowText)),
      available: false,
    );
    await openMenu(tester, 'macos');
    expect(entry, findsNothing);
    expect(cloud.reads, isEmpty);
    await host.dispose(tester);
  });

  testWidgets('no entry for a direct message', (tester) async {
    final host = await pump(
      tester,
      ChannelMenu(
        channel: channel(3, name: 'Sam', kind: ChannelKind.dm),
        child: const Text(rowText),
      ),
    );
    await openMenu(tester, 'macos');
    expect(entry, findsNothing);
    await host.dispose(tester);
  });

  testWidgets('a refusal keeps the dialog and says why', (tester) async {
    final host = await pump(
      tester,
      ChannelMenu(channel: forum, child: const Text(rowText)),
    );
    await openMenu(tester, 'macos');
    cloud.failure = offline();
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(find.text(en.newProjectErrOffline), findsOneWidget);
    await host.dispose(tester);
  });

  testWidgets('a refused reason says what to change and keeps the text', (
    tester,
  ) async {
    final host = await pump(
      tester,
      ChannelMenu(channel: forum, child: const Text(rowText)),
    );
    await openMenu(tester, 'macos');
    await tester.tap(entry);
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('cloudPlace.local')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const ValueKey('cloudPlace.reason')),
      'bothy_app_EXAMPLE0123456789',
    );
    cloud.failure = refusal(400, 'validation_failed');
    await tester.tap(find.byKey(const ValueKey('cloudPlace.save')));
    await tester.pumpAndSettle();
    expect(find.text(en.cloudPlaceReasonRefused), findsOneWidget);
    expect(find.text('bothy_app_EXAMPLE0123456789'), findsOneWidget);
    // The channel was deleted meanwhile.
    cloud.failure = refusal(404, 'not_found');
    await tester.tap(find.byKey(const ValueKey('cloudPlace.save')));
    await tester.pumpAndSettle();
    expect(find.text(en.problemNotFound), findsOneWidget);
    await host.dispose(tester);
  });

  testWidgets('projects: place, origin and reason; a tap changes it', (
    tester,
  ) async {
    final host = await pump(
      tester,
      Builder(
        builder: (context) => CloudPage(
          location:
              parseLocation(Uri.parse('/cloud/projects')) as CloudLocation,
          notFound: const Text('not found'),
        ),
      ),
    );
    await host.settle(tester);
    Finder card(Channel c) => find.byKey(ValueKey('cloud.place.${c.id.value}'));
    Finder inCard(Channel c, String s) =>
        find.descendant(of: card(c), matching: find.text(s));
    expect(inCard(forum, dsIsolate('shop')), findsOneWidget);
    expect(inCard(forum, 'Local, from the default'), findsOneWidget);
    // The project comes first, the other channels below their heading.
    expect(
      tester.getTopLeft(card(forum)).dy,
      lessThan(tester.getTopLeft(find.text(en.cloudOtherChannels)).dy),
    );
    expect(
      tester.getTopLeft(card(text)).dy,
      greaterThan(tester.getTopLeft(find.text(en.cloudOtherChannels)).dy),
    );
    await tester.tap(card(forum));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('cloudPlace.cloud')));
    await tester.pumpAndSettle();
    await tester.enterText(
      find.byKey(const ValueKey('cloudPlace.reason')),
      'Has its tests there',
    );
    await tester.tap(find.byKey(const ValueKey('cloudPlace.save')));
    await tester.pumpAndSettle();
    expect(inCard(forum, 'Cloud, set for the channel'), findsOneWidget);
    expect(
      inCard(forum, en.cloudPlaceReasonOf(dsIsolate('Has its tests there'))),
      findsOneWidget,
    );
    await host.dispose(tester);
  });
}
