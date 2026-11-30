// SPDX-License-Identifier: Apache-2.0

/// The actions of the first shortcut table of docs/spec/01-product.md 7 and their [Intent]
/// (brief M4-24 Scope).
///
/// The set is closed on purpose: it holds no approval and no other component action, so no
/// binding can ever reach a component (R-PR-04). A component reacts only to Enter or Space on
/// its focused button, which Flutter's default activation does, not this layer.
library;

import 'package:flutter/widgets.dart';

/// One action of the shortcut table of 01 7.
enum ShortcutAction {
  /// Opens the quick switcher (01 D6).
  quickSwitcher,

  /// Opens the search (01 D7).
  search,

  /// Searches in the open thread.
  searchInThread,

  /// A new post or a new chat in the current forum.
  newPost,

  /// Puts the focus into the input of the open history.
  focusInput,

  /// Opens the next channel or thread row of the sidebar.
  nextChannel,

  /// Opens the previous channel or thread row of the sidebar.
  previousChannel,

  /// Opens the next channel or thread row with unread items.
  nextUnreadChannel,

  /// Opens the previous channel or thread row with unread items.
  previousUnreadChannel,

  /// Pins or unpins the forum overview as a column (01 D15, M4-40).
  pinOverview,

  /// Moves the focus to the next column (F6).
  nextColumn,

  /// Moves the focus to the previous column (Shift+F6).
  previousColumn,

  /// Marks the open thread read (Esc in the history).
  markRead,

  /// Marks a thread unread from a message (a pointer gesture on the message).
  markUnread,

  /// Marks the open thread as done or reopens it.
  toggleDone,

  /// Stops the run of the open thread.
  stopRun,

  /// Expands or collapses the live box of the open thread.
  toggleLiveBox,

  /// Shows or hides the session column.
  toggleSessionColumn,

  /// Hides or shows the channel column next to an open thread (01 D1, D2; M4-42).
  toggleChannelColumn,

  /// Edits the last own message (arrow up in the empty input; the composer handles it).
  editLast,

  /// Sends the input (the composer handles it).
  send,

  /// A new line in the input (the composer handles it).
  newLine,

  /// Opens "Running now" (01 D10).
  runningNow,

  /// Opens the mentions.
  mentions,

  /// Opens the settings.
  settings,

  /// Shows the list of shortcuts.
  shortcutList,

  /// Opens hosts and the terminal (`/hosts`, M4-36).
  hostsTerminal,
}

/// The intent of one [ShortcutAction]: one class for every action, the action is a field
/// (the shortcut layer runs all of them through the same registry).
///
/// Example: `Actions.invoke(context, const AppIntent(ShortcutAction.quickSwitcher))`.
final class AppIntent extends Intent {
  /// Creates the intent of [action].
  const AppIntent(this.action);

  /// The action this intent stands for.
  final ShortcutAction action;
}

/// The intent of [action].
///
/// Example: `intentOf(ShortcutAction.search).action` is [ShortcutAction.search].
AppIntent intentOf(ShortcutAction action) => AppIntent(action);
