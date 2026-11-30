// SPDX-License-Identifier: Apache-2.0

// The sidebar builds only the rows whose data changed (finding #1260): the row models are equal
// by value, the tree's actions are one object, and a counter change of one channel leaves the
// row of another channel and the other space as they were.

import 'package:client/sidebar/channel_entry.dart';
import 'package:client/sidebar/sidebar_actions.dart';
import 'package:client/sidebar/sidebar_column.dart';
import 'package:client/sidebar/sidebar_model.dart';
import 'package:client/sidebar/sidebar_order.dart';
import 'package:client/sidebar/sidebar_threads.dart';
import 'package:client/sidebar/space_node.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/structure.dart';
import '../support/widgets.dart';

final Channel forum = channel(1, kind: ChannelKind.forum, name: 'server');
final Channel general = channel(2, name: 'general');
final Channel alerts = channel(3, spaceN: 2, name: 'alerts');

SidebarThreadGroup threadGroup(
  Channel c, {
  Map<ThreadId, ThreadCounts>? counts,
}) => selectSidebarThreads(
  channel: c,
  threads: [
    thread(1, title: 'Gateway resume', createdMinutes: 1),
    thread(2, title: 'Check migration', createdMinutes: 2),
  ],
  counts: counts ?? const {},
  runs: const [],
  selected: null,
  me: alex,
  now: t0,
  limits: const SidebarThreadLimits(
    window: Duration(hours: 72),
    perChannel: 8,
    forumPostsVisible: 15,
  ),
  expanded: true,
);

SidebarChannel row(Channel c, {int unread = 0}) => SidebarChannel(
  channel: c,
  counts: ThreadCounts(unread: unread, mentions: 0),
  runActive: false,
  muted: false,
  group: c.kind == ChannelKind.forum ? threadGroup(c) : null,
  newChatRows: const [SidebarNewChatRow.draft()],
);

List<SidebarSpaceNode> tree({int generalUnread = 0}) => [
  SidebarSpaceNode(
    entry: SidebarSpace(space: space(1)),
    channels: [
      row(forum),
      row(general, unread: generalUnread),
    ],
  ),
  SidebarSpaceNode(
    entry: SidebarSpace(space: space(2)),
    channels: [row(alerts)],
  ),
];

final SidebarActions actions = SidebarActions(
  onToggle: (_, _) {},
  onMove: (_, _) {},
  onOpenChannel: (_) {},
  onOpenThread: (_) {},
  onToggleGroup: (_, _) {},
  onAdd: (_) {},
);

Widget sidebar(List<SidebarSpaceNode> nodes) => SizedBox(
  width: 280,
  height: 700,
  child: SidebarView(
    productName: 'Team Chat',
    nodes: nodes,
    actions: actions,
    onSettings: () {},
    onLogout: () {},
  ),
);

ChannelEntry entryOf(WidgetTester tester, Channel c) =>
    tester.widget(find.byKey(ValueKey('sidebar.entry.${c.id.value}')));

SpaceNode nodeOf(WidgetTester tester, int n) => tester.widget(
  find.byWidgetPredicate(
    (w) => w is SpaceNode && w.node.entry.space.id == space(n).id,
  ),
);

void main() {
  group('equality', () {
    test('rows, groups and nodes built from equal data are equal', () {
      expect(row(forum), row(forum));
      expect(row(forum).hashCode, row(forum).hashCode);
      expect(threadGroup(forum), threadGroup(forum));
      expect(tree(), tree());
      expect(tree().first.hashCode, tree().first.hashCode);
      expect(
        SidebarNewChatSelection(forum.id, entry: 'e1'),
        SidebarNewChatSelection(forum.id, entry: 'e1'),
      );
      expect(SidebarSpace(space: space(1)), SidebarSpace(space: space(1)));
    });

    test(
      'a changed counter, thread counter or new chat row is a different row',
      () {
        expect(row(general, unread: 1), isNot(row(general)));
        expect(
          threadGroup(
            forum,
            counts: {thread(1).id: const ThreadCounts(unread: 1, mentions: 0)},
          ),
          isNot(threadGroup(forum)),
        );
        expect(
          SidebarChannel(
            channel: forum,
            counts: ThreadCounts.zero,
            runActive: false,
            muted: false,
            newChatRows: const [
              SidebarNewChatRow.sent(entryId: 'e1', title: 'Plan'),
            ],
          ),
          isNot(
            SidebarChannel(
              channel: forum,
              counts: ThreadCounts.zero,
              runActive: false,
              muted: false,
              newChatRows: const [
                SidebarNewChatRow.sent(
                  entryId: 'e1',
                  title: 'Plan',
                  failed: true,
                ),
              ],
            ),
          ),
        );
        expect(tree(generalUnread: 1), isNot(tree()));
      },
    );
  });

  testWidgets('a counter change of one channel builds only that row', (
    tester,
  ) async {
    desktopWindow(tester);
    await tester.pumpWidget(hostScreen(sidebar(tree())));
    await tester.pumpAndSettle();
    final forumBefore = entryOf(tester, forum);
    final generalBefore = entryOf(tester, general);
    final otherSpaceBefore = nodeOf(tester, 2);

    // A new tree with the same data: nothing is built again.
    await tester.pumpWidget(hostScreen(sidebar(tree())));
    expect(identical(entryOf(tester, forum), forumBefore), isTrue);
    expect(identical(entryOf(tester, general), generalBefore), isTrue);

    // One more unread message in #general.
    await tester.pumpWidget(hostScreen(sidebar(tree(generalUnread: 1))));
    await tester.pumpAndSettle();
    expect(identical(entryOf(tester, general), generalBefore), isFalse);
    expect(entryOf(tester, general).entry.counts.unread, 1);
    // The forum row, its thread rows and the other space are the widgets of the first build:
    // Flutter does not build an identical widget again.
    expect(identical(entryOf(tester, forum), forumBefore), isTrue);
    expect(identical(nodeOf(tester, 2), otherSpaceBefore), isTrue);
    expect(
      find.byKey(ValueKey('sidebar.thread.${thread(1).id.value}')),
      findsOneWidget,
    );
  });

  testWidgets(
    'new actions build the rows again, so a row never calls an old action',
    (tester) async {
      desktopWindow(tester);
      final opened = <String>[];
      Widget with_(String name) => hostScreen(
        SizedBox(
          width: 280,
          height: 700,
          child: SidebarView(
            productName: 'Team Chat',
            nodes: tree(),
            actions: SidebarActions(
              onToggle: (_, _) {},
              onMove: (_, _) {},
              onOpenChannel: (c) => opened.add('$name ${c.value}'),
            ),
            onSettings: () {},
            onLogout: () {},
          ),
        ),
      );
      await tester.pumpWidget(with_('first'));
      await tester.pumpAndSettle();
      await tester.pumpWidget(with_('second'));
      await tester.pumpAndSettle();
      await tester.tap(
        find.byKey(ValueKey('sidebar.channel.${general.id.value}')),
      );
      expect(opened, ['second ${general.id.value}']);
    },
  );
}
