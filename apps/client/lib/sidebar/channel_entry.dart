// SPDX-License-Identifier: Apache-2.0

/// A channel of the sidebar tree (components.md 7): `DsChannelRow` of M4-07 below its space,
/// and below it the channel's thread group (01 6.8, M4-40).
library;

import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:l10n/l10n.dart';

import '../menus/channel_menu.dart';
import 'sidebar_actions.dart';
import 'sidebar_arrange.dart';
import 'sidebar_drag.dart';
import 'sidebar_model.dart';
import 'sidebar_threads.dart';
import 'thread_entry.dart';

/// The row of [entry], indented below its space, with its thread group.
///
/// The row shows the states of components.md 7 (read, unread, mentions, active run, muted,
/// selected), the icon of the channel's kind with the kind sentence as its tooltip (01 6.8 item
/// 11), and the label `<Name>, <kind>, <n> unread, <m> mentions, run active`; a click or Enter
/// calls [SidebarActions.onOpenChannel] (the router path `/c/<id>`, which shows a forum's overview
/// D15). A right click, the menu key or Shift+F10 opens the channel's menu (M4-33).
///
/// With [SidebarActions.onOpenThread] the channel shows its thread group (01 6.8): the thread rows
/// of an expanded group, "Show more" or "Show less" ([SidebarActions.onShowAllPosts], M4-46) and
/// "All posts" at the end of a forum's group, its own arrow ([SidebarActions.onToggleGroup]) and
/// on a forum the "+" action ([SidebarActions.onAdd]). The arrow keys walk the tree (D-SB-8):
/// arrow right on the channel expands its group or enters its first row, arrow left collapses
/// it; arrow left on a thread row goes back to the channel. The open posts of a forum are dragged
/// among each other with [SidebarActions.onMoveThread] ([movePosts]) unless chats are arranged by
/// activity ([chatsArranged]); their menus and screen reader actions have "Move up" and "Move
/// down" (01 6.16, M4-51). The channel's own [moves] go to its menu and its row's screen reader
/// actions; the channel row is dragged through [channelDrag] ([SidebarDragRow] of its space).
/// Text channel threads keep their order (D-M4-51-1).
class ChannelEntry extends StatefulWidget {
  /// Creates the entry.
  const ChannelEntry({
    super.key,
    required this.entry,
    required this.actions,
    required this.selected,
    this.selectedThread,
    this.onParent,
    this.selectedNewChat,
    this.moves,
    this.movePosts = true,
    this.chatsArranged = true,
    this.touch = false,
    this.channelDrag,
    this.archive,
  });

  /// What the rows do.
  final SidebarActions actions;

  /// The personal archive entry of the row (01 6.22): "Archive project", "Archive" or, in the
  /// section "Archived", "Restore" in its menu and its screen reader actions; null for none.
  final ChannelArchive? archive;

  /// Wraps the channel row (only the row, not its thread group) so it is dragged among the
  /// channels of its space (01 6.16, M4-51), or null.
  final Widget Function(Widget row)? channelDrag;

  /// "Move up" and "Move down" of the channel (01 6.16, M4-51), or null for none.
  final SidebarMoves? moves;

  /// Whether the open posts of the forum move with [SidebarActions.onMoveThread] (01 6.16,
  /// M4-51); false for a row of the section "Archived".
  final bool movePosts;

  /// Whether the posts of the forum are arranged by activity ("Arrange chats automatically").
  final bool chatsArranged;

  /// Whether the screen is a touch screen: a long press starts a drag (D-M4-51-6).
  final bool touch;

  /// The new chat row the route selects, or null (brief M4-41).
  final SidebarNewChatSelection? selectedNewChat;

  /// The channel with its counters, states and thread group.
  final SidebarChannel entry;

  /// Whether the route shows this channel or one of its threads.
  final bool selected;

  /// The thread the route shows, or null.
  final ThreadId? selectedThread;

  /// Moves the focus to the parent row, the space (arrow left, D-SB-8), or null.
  final VoidCallback? onParent;

  /// Opens the channel.
  void _open() => actions.onOpenChannel(entry.channel.id);

  /// Opens a thread of the group; null shows no group (tests of the tree without groups).
  ValueChanged<ThreadId>? get _onOpenThread => actions.onOpenThread;

  /// Collapses or expands the group with the requested expanded state, or null.
  ValueChanged<bool>? get _onToggleGroup => switch (actions.onToggleGroup) {
    final toggle? => (expanded) => toggle(entry.channel.id, expanded),
    null => null,
  };

  /// "Show more" (true) or "Show less" (false) of a forum group, or null for no such row.
  ValueChanged<bool>? get _onShowAllPosts => switch (actions.onShowAllPosts) {
    final show? => (inFull) => show(entry.channel.id, inFull),
    null => null,
  };

  /// The "+" action of a forum (01 6.8 item 8), or null for none.
  VoidCallback? get _onAdd => switch (actions.onAdd) {
    final add? => () => add(entry.channel.id),
    null => null,
  };

  /// Opens a new chat row of this forum: its draft (null) or the sent post of an outbox entry;
  /// null shows none.
  ValueChanged<String?>? get _onOpenNewChat => switch (actions.onOpenNewChat) {
    final open? => (entryId) => open(entry.channel.id, entryId),
    null => null,
  };

  /// Moves an open post of the forum to an index among the post rows on screen (in the list
  /// without it), or null for no drag.
  void Function(ThreadId thread, int to)? get _onMoveThread =>
      switch (actions.onMoveThread) {
        final move? when movePosts => (thread, to) => move(
          entry.channel.id,
          thread,
          to,
        ),
        _ => null,
      };

  @override
  State<ChannelEntry> createState() => _ChannelEntryState();
}

class _ChannelEntryState extends State<ChannelEntry> {
  final FocusNode _channel = FocusNode(debugLabel: 'sidebar.channel');
  final FocusNode _allPosts = FocusNode(debugLabel: 'sidebar.allPosts');
  final FocusNode _more = FocusNode(debugLabel: 'sidebar.morePosts');
  final Map<ThreadId, FocusNode> _threads = {};
  final Map<String, FocusNode> _newChats = {};

  @override
  void dispose() {
    _channel.dispose();
    _allPosts.dispose();
    _more.dispose();
    for (final n in [..._threads.values, ..._newChats.values]) {
      n.dispose();
    }
    super.dispose();
  }

  FocusNode _threadNode(ThreadId id) =>
      _threads.putIfAbsent(id, () => FocusNode(debugLabel: 'sidebar.thread'));

  /// The key of a new chat row: its outbox entry, or `draft`.
  static String _newChatKey(SidebarNewChatRow row) => row.entryId ?? 'draft';

  FocusNode _newChatNode(SidebarNewChatRow row) => _newChats.putIfAbsent(
    _newChatKey(row),
    () => FocusNode(debugLabel: 'sidebar.newChat'),
  );

  /// Drops the nodes of rows that left, so the maps do not grow with every row ever shown.
  void _prune(Iterable<ThreadId> shown, Iterable<String> newChats) {
    _dropAbsent(_threads, shown.toSet());
    _dropAbsent(_newChats, newChats.toSet());
  }

  static void _dropAbsent<K>(Map<K, FocusNode> nodes, Set<K> keep) {
    final gone = [
      for (final id in nodes.keys)
        if (!keep.contains(id)) id,
    ];
    for (final id in gone) {
      // The row that held it is gone from the tree in this build; dispose after the frame.
      final node = nodes.remove(id)!;
      WidgetsBinding.instance.addPostFrameCallback((_) => node.dispose());
    }
  }

  KeyEventResult _onChannelKey(FocusNode _, KeyEvent event) {
    if (event is! KeyDownEvent || !_channel.hasPrimaryFocus) {
      return KeyEventResult.ignored;
    }
    final e = widget.entry;
    final toggle = widget._onToggleGroup;
    final grouped = toggle != null && e.hasGroup;
    if (event.logicalKey == LogicalKeyboardKey.arrowRight) {
      if (!grouped) return KeyEventResult.ignored;
      final newChats = widget._onOpenNewChat == null
          ? const <SidebarNewChatRow>[]
          : e.visibleNewChatRows;
      if (!e.expanded) {
        toggle(true);
      } else if (newChats.isNotEmpty) {
        _newChatNode(newChats.first).requestFocus();
      } else if (e.visibleThreads.isNotEmpty) {
        _threadNode(e.visibleThreads.first.thread.id).requestFocus();
      }
      return KeyEventResult.handled;
    }
    if (event.logicalKey == LogicalKeyboardKey.arrowLeft) {
      // An expanded group collapses; otherwise the focus goes to the space (D-SB-8).
      if (grouped && e.expanded) {
        toggle(false);
        return KeyEventResult.handled;
      }
      final parent = widget.onParent;
      if (parent == null) return KeyEventResult.ignored;
      parent();
      return KeyEventResult.handled;
    }
    return KeyEventResult.ignored;
  }

  KeyEventResult _onRowKey(FocusNode node, KeyEvent event) {
    if (event is! KeyDownEvent) return KeyEventResult.ignored;
    if (event.logicalKey == LogicalKeyboardKey.arrowLeft) {
      _channel.requestFocus();
      return KeyEventResult.handled;
    }
    // A thread row has no group of its own (01 3.1: no threads in threads).
    if (event.logicalKey == LogicalKeyboardKey.arrowRight) {
      return KeyEventResult.handled;
    }
    return KeyEventResult.ignored;
  }

  /// The drag of the open forum post [r] at index [i] of [count] post rows (01 6.16, M4-51); a
  /// text channel thread, or a forum without [SidebarActions.onMoveThread], is not wrapped.
  Widget _post(int i, int count, Widget row, SidebarThread r) {
    final move = widget._onMoveThread;
    if (move == null || widget.entry.channel.kind != ChannelKind.forum) {
      return row;
    }
    return SidebarDragRow(
      key: ValueKey('sidebar.dragPost.${r.thread.id.value}'),
      data: SidebarDragData(
        level: SidebarLevel.chats,
        parent: widget.entry.channel.id.value,
        id: r.thread.id.value,
        index: i,
      ),
      label: r.thread.title,
      // 01 6.24: a pinned post stays on top; it neither lifts nor takes a drop.
      enabled: !widget.chatsArranged && !r.pinned,
      arranged: widget.chatsArranged,
      touch: widget.touch,
      onDrop: (id, to) => move(ThreadId.parse(id), to),
      child: row,
    );
  }

  /// "Move up" and "Move down" of the post at index [i] of [count] post rows, the first
  /// [pinned] of them pinned (01 6.24): a pinned post does not move, and an unpinned one moves
  /// only among the unpinned ones.
  SidebarMoves? _postMoves(ThreadId id, int i, int count, int pinned) {
    final move = widget._onMoveThread;
    if (move == null || widget.entry.channel.kind != ChannelKind.forum) {
      return null;
    }
    if (widget.chatsArranged) return const SidebarMoves(arranged: true);
    if (i < pinned) return const SidebarMoves();
    return SidebarMoves(
      up: i > pinned ? () => move(id, i - 1) : null,
      down: i < count - 1 ? () => move(id, i + 1) : null,
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = AppLocalizations.of(context);
    final w = widget;
    final e = w.entry;
    final grouped = w._onOpenThread != null;
    final rows = grouped ? e.visibleThreads : const <SidebarThread>[];
    final newChats = grouped && w._onOpenNewChat != null
        ? e.visibleNewChatRows
        : const <SidebarNewChatRow>[];
    _prune(
      [for (final r in rows) r.thread.id],
      [for (final r in newChats) _newChatKey(r)],
    );
    final newChat = w.selectedNewChat;
    final threadSelected =
        rows.any((r) => r.thread.id == w.selectedThread) ||
        (newChat != null && newChat.forum == e.channel.id);
    final forum = e.channel.kind == ChannelKind.forum;
    final rest = grouped ? e.allPostsCounts : null;
    final more = grouped && w._onShowAllPosts != null ? e.morePosts : null;
    final addLabel = e.channel.projectBound
        ? l.sidebarNewChatIn(e.channel.name)
        : l.sidebarNewPostIn(e.channel.name);
    final channelRowOnly = Padding(
      padding: const EdgeInsetsDirectional.only(
        start: DsSpace.s16,
        end: DsSpace.s4,
      ),
      // The keys are handled below the menu region: its menu anchor binds the arrow keys to
      // directional focus for every row inside it.
      child: ChannelMenu(
        channel: e.channel,
        // 01 6.8 item 8: the context menu of a forum has the same entry as "+".
        newChatLabel: forum && w._onAdd != null ? addLabel : null,
        onNewChat: forum ? w._onAdd : null,
        moves: w.moves,
        archive: w.archive,
        child: Focus(
          canRequestFocus: false,
          skipTraversal: true,
          includeSemantics: false,
          onKeyEvent: _onChannelKey,
          child: Semantics(
            customSemanticsActions: w.archive == null
                ? w.moves?.semanticsActions(l)
                : {
                    ...?w.moves?.semanticsActions(l),
                    ...w.archive!.semanticsActions(l, e.channel),
                  },
            child: DsChannelRow(
              grouped ? e.treeRowData : e.rowData,
              key: ValueKey('sidebar.channel.${e.channel.id.value}'),
              // With a thread row of this channel selected, the row is the one marked (D1).
              selected: w.selected && !threadSelected,
              // The forum of the open post still offers "+" (D1: `{} server [+]`).
              current: w.selected,
              onOpen: w._open,
              focusNode: _channel,
              groupExpanded: grouped && e.hasGroup ? e.expanded : null,
              onToggleGroup: grouped && e.hasGroup ? w._onToggleGroup : null,
              addLabel: forum && w._onAdd != null ? addLabel : null,
              onAdd: forum ? w._onAdd : null,
            ),
          ),
        ),
      ),
    );
    // Only the channel row lifts the channel: a drag on one of its posts must never move the
    // forum (review of M4-51).
    final channelRow = (w.channelDrag ?? (row) => row)(channelRowOnly);
    if (rows.isEmpty && newChats.isEmpty) return channelRow;
    // The channel with its rows is one node inside the space's group, and the rows one node
    // below the channel row, so VoiceOver and TalkBack get the levels space, channel, thread as
    // nesting of the semantics tree (components.md 7; brief M5-15 requirement 15): Flutter has
    // no tree role or level to set.
    return Semantics(
      container: true,
      explicitChildNodes: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          channelRow,
          Semantics(
            container: true,
            explicitChildNodes: true,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              mainAxisSize: MainAxisSize.min,
              children: [
                // The draft row and the sent posts at the top of the group (01 6.8 item 8,
                // M4-41).
                for (final (i, r) in newChats.indexed)
                  NewChatEntry(
                    channel: e.channel.id,
                    row: r,
                    selected: newChat?.selects(e.channel.id, r) ?? false,
                    last:
                        rest == null &&
                        rows.isEmpty &&
                        i == newChats.length - 1,
                    onOpen: () => w._onOpenNewChat!(r.entryId),
                    focusNode: _newChatNode(r),
                    onKeyEvent: _onRowKey,
                  ),
                for (final (i, r) in rows.indexed)
                  _post(
                    i,
                    rows.length,
                    ThreadEntry(
                      entry: r,
                      channel: e.channel,
                      selected: r.thread.id == w.selectedThread,
                      last:
                          rest == null && more == null && i == rows.length - 1,
                      onOpen: () => w._onOpenThread!(r.thread.id),
                      focusNode: _threadNode(r.thread.id),
                      onKeyEvent: _onRowKey,
                      moves: _postMoves(
                        r.thread.id,
                        i,
                        rows.length,
                        rows.where((p) => p.pinned).length,
                      ),
                    ),
                    r,
                  ),
                if (more != null)
                  MorePostsEntry(
                    channel: e.channel.id,
                    more: more,
                    onToggle: w._onShowAllPosts!,
                    focusNode: _more,
                    onKeyEvent: _onRowKey,
                  ),
                if (rest != null)
                  AllPostsEntry(
                    channel: e.channel.id,
                    counts: rest,
                    onOpen: w._open,
                    focusNode: _allPosts,
                    onKeyEvent: _onRowKey,
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
