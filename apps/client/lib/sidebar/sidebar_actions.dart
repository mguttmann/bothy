// SPDX-License-Identifier: Apache-2.0

/// The actions of the sidebar tree in one object, and the row memo that keeps an unchanged row
/// from being built again (finding #1260): the tree hands one [SidebarActions] down instead of a
/// callback parameter per action and level.
library;

import 'package:domain/domain.dart';
import 'package:flutter/widgets.dart';

import 'sidebar_model.dart';

/// What the rows of the sidebar tree do; null for an action the sidebar does not offer.
///
/// Equal by identity: the sidebar column keeps one object while the actions on offer stay the
/// same, and each action reads the current state when it runs, so a row built with the same
/// object and equal data is not built again ([SidebarMemo]).
final class SidebarActions {
  /// Creates the actions.
  const SidebarActions({
    required this.onToggle,
    required this.onMove,
    required this.onOpenChannel,
    this.onOpenThread,
    this.onToggleGroup,
    this.onShowAllPosts,
    this.onAdd,
    this.onNewProject,
    this.onAddFolderForums,
    this.onNewAgent,
    this.onOpenNewChat,
    this.onMoveChannel,
    this.onMoveThread,
    this.onSetHidden,
    this.onToggleArchived,
    this.onCreateSpace,
  });

  /// Collapses or expands a space.
  final void Function(SidebarSpaceNode node, bool expanded) onToggle;

  /// Moves a space to a new index (in the list without it).
  final void Function(SpaceId space, int to) onMove;

  /// Opens a channel.
  final ValueChanged<ChannelId> onOpenChannel;

  /// Opens a thread row; null shows no thread groups (tests of the tree without them).
  final ValueChanged<ThreadId>? onOpenThread;

  /// Collapses or expands the thread group of a channel (01 6.8 item 7).
  final void Function(ChannelId channel, bool expanded)? onToggleGroup;

  /// Lists every open post of a forum's group (true, "Show more") or the newest ones (false,
  /// "Show less"); null shows no such row (01 6.8 item 3, M4-46).
  final void Function(ChannelId forum, bool inFull)? onShowAllPosts;

  /// The "+" action of a forum row (01 6.8 item 8), or null for none.
  final ValueChanged<ChannelId>? onAdd;

  /// The action "New project" of a space row and its menu (01 6.9 item 1), or null for none.
  final ValueChanged<Space>? onNewProject;

  /// The space menu entry "Add forums for existing folders" (01 6.10 item 1), or null for none.
  final ValueChanged<Space>? onAddFolderForums;

  /// The space menu entry "New agent" (01 6.20 item 1), or null for none.
  final ValueChanged<Space>? onNewAgent;

  /// Opens a new chat row of a forum: its draft (entry null) or a sent post; null for none.
  final void Function(ChannelId forum, String? entry)? onOpenNewChat;

  /// Moves a channel within its space to an index (in the list without it), or null for no
  /// drag (01 6.16).
  final void Function(SpaceId space, ChannelId channel, int to)? onMoveChannel;

  /// Moves an open post within its forum to an index among the post rows on screen, or null
  /// for no drag (01 6.16).
  final void Function(ChannelId forum, ThreadId thread, int to)? onMoveThread;

  /// Archives (true) or restores (false) a channel in the person's own sidebar (01 6.22), or
  /// null for no such entry.
  final void Function(ChannelId channel, bool hidden)? onSetHidden;

  /// Expands (true) or collapses the section "Archived (n)" of a space on this device, or null.
  final void Function(SpaceId space, bool expanded)? onToggleArchived;

  /// "Create space..." of the empty tree (01 6.25), or null for none.
  final VoidCallback? onCreateSpace;
}

/// Builds [builder] again only when [deps] changes (`==`) or an inherited widget it reads
/// changes; otherwise it hands Flutter the widget it built last, so the row below is not built
/// again (finding #1260). [deps] holds everything [builder] reads, as a record.
class SidebarMemo extends StatefulWidget {
  /// Creates the memo.
  const SidebarMemo({super.key, required this.deps, required this.builder});

  /// What [builder] reads; equal values reuse the last widget.
  final Object? deps;

  /// Builds the row.
  final WidgetBuilder builder;

  @override
  State<SidebarMemo> createState() => _SidebarMemoState();
}

class _SidebarMemoState extends State<SidebarMemo> {
  Widget? _built;
  Object? _deps;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _built = null;
  }

  @override
  void reassemble() {
    super.reassemble();
    _built = null;
  }

  @override
  Widget build(BuildContext context) {
    final built = _built;
    if (built != null && _deps == widget.deps) return built;
    _deps = widget.deps;
    return _built = widget.builder(context);
  }
}
