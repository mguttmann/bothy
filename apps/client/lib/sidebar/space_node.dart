// SPDX-License-Identifier: Apache-2.0

/// A space node of the sidebar tree: `DsSpaceRow` of M4-07 with its channels below it when
/// expanded (components.md 7).
library;

import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:l10n/l10n.dart';

import '../menus/channel_menu.dart' show ChannelArchive;
import '../menus/space_menu.dart';
import 'archived_section.dart';
import 'channel_entry.dart';
import 'sidebar_actions.dart';
import 'sidebar_arrange.dart';
import 'sidebar_drag.dart';
import 'sidebar_model.dart';

/// The node of [node].
///
/// The space row toggles with a click, Enter, arrow left and arrow right
/// ([SidebarActions.onToggle] gets the requested expanded state); screen readers get the expanded
/// or collapsed state and the actions "Move up" and "Move down" ([onMoveUp], [onMoveDown]; null
/// when the space is at that end), the keyboard and screen reader way to change the personal
/// order besides dragging. The channels follow when the space is expanded, each with its thread
/// group when [SidebarActions.onOpenThread] is given (01 6.8). A right click, the menu key or
/// Shift+F10 opens the space's menu (M4-33), which also has "Move up" and "Move down" (01 6.16,
/// M4-51). The space row starts the drag of the space ([dragHandle]); the channels of the space
/// are dragged among each other with [SidebarActions.onMoveChannel] and the open posts of a forum
/// with [SidebarActions.onMoveThread], unless [arrangement] arranges their level by activity
/// (D-M4-51-6). Below the channels the section "Archived (n)" lists the channels the person
/// archived in the own sidebar while it is expanded ([SidebarActions.onToggleArchived]); every
/// channel row's menu archives or restores it ([SidebarActions.onSetHidden], 01 6.22). A channel
/// whose row data and selection did not change is not built again ([SidebarMemo]).
class SpaceNode extends StatefulWidget {
  /// Creates the node.
  const SpaceNode({
    super.key,
    required this.node,
    required this.actions,
    required this.selectedChannel,
    this.selectedThread,
    this.selectedNewChat,
    this.onMoveUp,
    this.onMoveDown,
    this.dragHandle,
    this.arrangement = const SidebarArrangement(),
    this.touch = false,
  });

  /// What the rows do.
  final SidebarActions actions;

  /// Which levels are arranged by activity (01 6.16).
  final SidebarArrangement arrangement;

  /// Whether the screen is a touch screen: a long press starts a drag (D-M4-51-6).
  final bool touch;

  /// The space with its channels.
  final SidebarSpaceNode node;

  /// The selected channel, or null.
  final ChannelId? selectedChannel;

  /// The thread the route shows, or null.
  final ThreadId? selectedThread;

  /// The new chat row the route selects, or null (brief M4-41).
  final SidebarNewChatSelection? selectedNewChat;

  /// Wraps the space row so it starts a drag of the space (the list's drag listener), or null.
  final Widget Function(Widget row)? dragHandle;

  /// Moves the space one place up; null at the top.
  final VoidCallback? onMoveUp;

  /// Moves the space one place down; null at the bottom.
  final VoidCallback? onMoveDown;

  @override
  State<SpaceNode> createState() => _SpaceNodeState();
}

class _SpaceNodeState extends State<SpaceNode> {
  /// The node of the space row: arrow left on one of its channels comes back here (D-SB-8).
  final FocusNode _row = FocusNode(debugLabel: 'sidebar.space');

  @override
  void dispose() {
    _row.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final SpaceNode(
      :node,
      :actions,
      :selectedChannel,
      :selectedThread,
      :selectedNewChat,
      :onMoveUp,
      :onMoveDown,
      :dragHandle,
      :arrangement,
      :touch,
    ) = widget;
    final onSetHidden = actions.onSetHidden;
    final onNewProject = actions.onNewProject;
    final onAddFolderForums = actions.onAddFolderForums;
    final onNewAgent = actions.onNewAgent;
    final onToggleArchived = actions.onToggleArchived;
    final space = node.entry.space;
    final moveChannel = actions.onMoveChannel;
    final onMoveChannel = moveChannel == null
        ? null
        : (ChannelId channel, int to) => moveChannel(space.id, channel, to);
    ChannelArchive? archiveOf(SidebarChannel c, {required bool archived}) =>
        onSetHidden == null
        ? null
        : ChannelArchive(
            archived: archived,
            onSet: (hidden) => onSetHidden(c.channel.id, hidden),
          );
    // A channel row is built again only when what it shows changes (finding #1260).
    Widget entry(
      SidebarChannel c, {
      required Object? place,
      required ChannelEntry Function() build,
    }) => SidebarMemo(
      key: ValueKey(c.channel.id),
      deps: (
        c,
        place,
        actions,
        selectedChannel,
        selectedThread,
        selectedNewChat,
        arrangement,
        touch,
      ),
      builder: (_) => build(),
    );
    Widget archivedEntry(SidebarChannel c) => entry(
      c,
      place: null,
      build: () => ChannelEntry(
        key: ValueKey('sidebar.entry.${c.channel.id.value}'),
        archive: archiveOf(c, archived: true),
        chatsArranged: arrangement.isAuto(SidebarLevel.chats),
        touch: touch,
        entry: c,
        actions: actions,
        movePosts: false,
        selected: c.channel.id == selectedChannel,
        selectedThread: selectedThread,
        selectedNewChat: selectedNewChat,
        onParent: _row.requestFocus,
      ),
    );
    final spacesArranged = arrangement.isAuto(SidebarLevel.spaces);
    final channelsArranged = arrangement.isAuto(SidebarLevel.channels);
    final count = node.channels.length;
    // 01 6.24: the pinned channels lead the space; they do not move, and the others move only
    // among themselves.
    final pinned = node.channels.where((c) => c.pinned).length;
    SidebarMoves? channelMoves(ChannelId id, int i) {
      final move = onMoveChannel;
      if (move == null) return null;
      if (channelsArranged) return const SidebarMoves(arranged: true);
      if (i < pinned) return const SidebarMoves();
      return SidebarMoves(
        up: i > pinned ? () => move(id, i - 1) : null,
        down: i < count - 1 ? () => move(id, i + 1) : null,
      );
    }

    final newProject = onNewProject == null ? null : () => onNewProject(space);
    final newProjectLabel = newProject == null
        ? null
        : l.newProjectIn(space.name);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        // One node: the row with its name, state and the move actions; without the merge the
        // actions sat on an unnamed node of their own around the row, which VoiceOver stops at
        // without a name (brief M5-10).
        (dragHandle ?? (row) => row)(
          MergeSemantics(
            child: Semantics(
              customSemanticsActions: {
                CustomSemanticsAction(label: l.sidebarMoveUp): ?onMoveUp,
                CustomSemanticsAction(label: l.sidebarMoveDown): ?onMoveDown,
              },
              child: Container(
                constraints: BoxConstraints(
                  minHeight: context.dsDensity.rowChannel,
                ),
                alignment: Alignment.centerLeft,
                padding: const EdgeInsets.only(top: DsSpace.s4),
                child: SpaceMenu(
                  space: space,
                  newProjectLabel: newProjectLabel,
                  onNewProject: newProject,
                  onAddFolderForums: onAddFolderForums == null
                      ? null
                      : () => onAddFolderForums(space),
                  onNewAgent: onNewAgent == null
                      ? null
                      : () => onNewAgent(space),
                  moves: SidebarMoves(
                    up: onMoveUp,
                    down: onMoveDown,
                    arranged: spacesArranged,
                  ),
                  child: DsSpaceRow(
                    node.rowData,
                    key: ValueKey('sidebar.space.${node.entry.space.id.value}'),
                    onToggle: (expanded) => actions.onToggle(node, expanded),
                    focusNode: _row,
                    addLabel: newProjectLabel,
                    onAdd: newProject,
                  ),
                ),
              ),
            ),
          ),
        ),
        if (node.expanded)
          for (final (i, c) in node.channels.indexed)
            entry(
              c,
              // What the drag and the moves of the row read besides its data.
              place: (i, count, pinned),
              build: () => ChannelEntry(
                key: ValueKey('sidebar.entry.${c.channel.id.value}'),
                // Only the channel row lifts the channel, never one of its posts.
                channelDrag: (row) => SidebarDragRow(
                  key: ValueKey('sidebar.dragChannel.${c.channel.id.value}'),
                  data: SidebarDragData(
                    level: SidebarLevel.channels,
                    parent: space.id.value,
                    id: c.channel.id.value,
                    index: i,
                  ),
                  label: c.channel.name,
                  enabled:
                      onMoveChannel != null && !channelsArranged && !c.pinned,
                  arranged: onMoveChannel != null && channelsArranged,
                  touch: touch,
                  onDrop: (id, to) => onMoveChannel!(ChannelId.parse(id), to),
                  child: row,
                ),
                moves: channelMoves(c.channel.id, i),
                archive: archiveOf(c, archived: false),
                chatsArranged: arrangement.isAuto(SidebarLevel.chats),
                touch: touch,
                entry: c,
                actions: actions,
                selected: c.channel.id == selectedChannel,
                selectedThread: selectedThread,
                selectedNewChat: selectedNewChat,
                onParent: _row.requestFocus,
              ),
            ),
        // 01 6.22 item 2: the archived channels at the very bottom of the space group.
        if (node.expanded && node.archived.isNotEmpty) ...[
          ArchivedSection(
            space: space.id,
            count: node.archived.length,
            expanded: node.archivedExpanded,
            counts: ThreadCounts(
              unread: node.archived.fold(0, (n, c) => n + c.counts.unread),
              mentions: node.archived.fold(0, (n, c) => n + c.counts.mentions),
            ),
            onToggle: onToggleArchived == null
                ? (_) {}
                : (expanded) => onToggleArchived(space.id, expanded),
          ),
          for (final c in node.visibleArchived) archivedEntry(c),
        ],
      ],
    );
  }
}
