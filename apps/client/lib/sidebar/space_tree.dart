// SPDX-License-Identifier: Apache-2.0

/// The tree of spaces, channels and thread rows (components.md 7; 01 6.8): spaces in the
/// person's order, dragged into a new order by their row (brief M4-19 Design note 2) with the
/// mouse or, on a touch screen, after a long press; channels and forum posts are dragged within
/// their parent (01 6.16, brief M4-51).
library;

import 'package:design_system/design_system.dart';
import 'package:domain/domain.dart';
import 'package:flutter/material.dart';
import 'package:l10n/l10n.dart';

import 'sidebar_actions.dart';
import 'sidebar_arrange.dart';
import 'sidebar_drag.dart';
import 'sidebar_model.dart';
import 'space_node.dart';

/// The tree of [nodes].
///
/// Dragging a space row moves the space; [SidebarActions.onMove] gets the space and its index in
/// the list without it (the input of `moveSpace`). The list scrolls and builds its spaces
/// lazily. With [SidebarActions.onOpenThread] every channel shows its thread group (01 6.8). A
/// space whose node and selection did not change is not built again ([SidebarMemo]).
class SpaceTree extends StatelessWidget {
  /// Creates the tree.
  const SpaceTree({
    super.key,
    required this.nodes,
    required this.actions,
    required this.selectedChannel,
    this.selectedThread,
    this.selectedNewChat,
    this.arrangement = const SidebarArrangement(),
    this.touch = false,
  });

  /// What the rows do.
  final SidebarActions actions;

  /// Which levels are arranged by activity (01 6.16): an automatic level cannot be dragged.
  final SidebarArrangement arrangement;

  /// Whether the screen is a touch screen: a long press starts a drag (D-M4-51-6).
  final bool touch;

  /// The spaces in order with their channels.
  final List<SidebarSpaceNode> nodes;

  /// The selected channel, or null.
  final ChannelId? selectedChannel;

  /// The thread the route shows, or null.
  final ThreadId? selectedThread;

  /// The new chat row the route selects, or null (brief M4-41).
  final SidebarNewChatSelection? selectedNewChat;

  @override
  Widget build(BuildContext context) {
    if (nodes.isEmpty) {
      final create = actions.onCreateSpace;
      return Padding(
        padding: const EdgeInsets.all(DsSpace.s12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              AppLocalizations.of(context).sidebarNoSpaces,
              style: dsTextStyle(DsType.bodySm)
                  .copyWith(color: context.dsColors.textOnSidebarSecondary),
            ),
            // 01 6.25: an owner of a fresh installation starts here.
            if (create != null) ...[
              const SizedBox(height: DsSpace.s8),
              DsButton(
                key: const ValueKey('sidebar.createSpace'),
                label: AppLocalizations.of(context).structureCreateSpaceMenu,
                onPressed: create,
              ),
            ],
          ],
        ),
      );
    }
    return ReorderableListView.builder(
      key: const ValueKey('sidebar.tree'),
      buildDefaultDragHandles: false,
      padding: const EdgeInsets.symmetric(horizontal: DsSpace.s4),
      itemCount: nodes.length,
      // The dragged space keeps the sidebar's surface, not the canvas of a Material card.
      proxyDecorator: (child, _, _) => Material(
        color: context.dsColors.surfaceSidebarSelected,
        child: child,
      ),
      onReorderItem: (from, to) =>
          actions.onMove(nodes[from].entry.space.id, to),
      itemBuilder: (context, i) {
        final node = nodes[i];
        final id = node.entry.space.id;
        final arranged = arrangement.isAuto(SidebarLevel.spaces);
        return KeyedSubtree(
          key: ValueKey('sidebar.node.${id.value}'),
          // The list gives every item the actions to move it on a node of its own; the space's
          // name makes that node say which space it moves (brief M5-10).
          child: Semantics(
            label: AppLocalizations.of(context)
                .sidebarSpaceGroup(node.entry.space.name),
            child: SidebarMemo(
              deps: (
                node,
                i,
                nodes.length,
                actions,
                selectedChannel,
                selectedThread,
                selectedNewChat,
                arrangement,
                touch,
              ),
              builder: (_) => SpaceNode(
                node: node,
                actions: actions,
                selectedChannel: selectedChannel,
                selectedThread: selectedThread,
                selectedNewChat: selectedNewChat,
                onMoveUp: !arranged && i > 0
                    ? () => actions.onMove(id, i - 1)
                    : null,
                onMoveDown: !arranged && i < nodes.length - 1
                    ? () => actions.onMove(id, i + 1)
                    : null,
                arrangement: arrangement,
                touch: touch,
                // The space row starts the drag of the space; on a touch screen after a long
                // press, so a swipe scrolls the list (D-M4-51-6). An automatic level shows the
                // note instead.
                dragHandle: (row) => arranged
                    ? SidebarArrangedRow(
                        level: SidebarLevel.spaces,
                        touch: touch,
                        child: row,
                      )
                    : touch
                    ? ReorderableDelayedDragStartListener(index: i, child: row)
                    : ReorderableDragStartListener(index: i, child: row),
              ),
            ),
          ),
        );
      },
    );
  }
}
