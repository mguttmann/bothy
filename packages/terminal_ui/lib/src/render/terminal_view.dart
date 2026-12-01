// SPDX-License-Identifier: Apache-2.0

/// The renderer `xterm` of one tab (docs/spec/24-terminal.md 12, docs/spec/15-client-architecture.md
/// 23.4): the theme from the tokens, the font size of `client.terminal.font_size_default`, the
/// escape filter in front (in `TerminalScreen`), copy only by the person, the paste guard, and
/// hyperlinks that open only after a click and a confirmation.
library;

import 'dart:async';

import 'package:design_system/design_system.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/gestures.dart' show PointerDeviceKind, kTouchSlop;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:l10n/l10n.dart' show AppLocalizations;
import 'package:terminal_ui/src/controller/terminal_controller.dart';
import 'package:terminal_ui/src/perf/perf_hooks.dart';
import 'package:terminal_ui/src/render/mouse_selection.dart';
import 'package:terminal_ui/src/render/paste_guard.dart';
import 'package:terminal_ui/src/render/semantics.dart';
import 'package:terminal_ui/src/render/terminal_marks.dart';
import 'package:terminal_ui/src/render/terminal_screen.dart';
import 'package:terminal_ui/src/render/terminal_text_input.dart';
import 'package:terminal_ui/src/render/terminal_theme.dart';
import 'package:terminal_ui/src/widgets/link_confirm_dialog.dart';
import 'package:xterm/xterm.dart' as xterm show TerminalController;
import 'package:xterm/xterm.dart'
    show CellOffset, Terminal, TerminalStyle, TerminalView, TerminalViewState;

/// The intent of a paste through the guard; the shortcuts of the view map the paste keys to
/// it instead of xterm's own paste, which would paste without asking.
class GuardedPasteIntent extends Intent {
  /// Creates the intent.
  const GuardedPasteIntent();
}

/// The intent of the command "Read screen" (01 7 and 8): announces the visible lines. Its keys
/// reach a screen reader where the platform ignores custom semantics actions (macOS, Windows,
/// the browser).
class ReadScreenIntent extends Intent {
  /// Creates the intent.
  const ReadScreenIntent();
}

bool _apple(TargetPlatform platform) =>
    platform == TargetPlatform.macOS || platform == TargetPlatform.iOS;

/// The keys of "Read screen" on [platform] as the screen names them, with the key names of [l]
/// as the shortcut list words them: Cmd+Shift+S on Apple systems, Ctrl+Shift+S elsewhere
/// (R-PR-10: only with the platform modifier); German reads "Strg+Umschalt+S".
String terminalReadScreenKeys(TargetPlatform platform, AppLocalizations l) =>
    '${_apple(platform) ? l.shortcutKeyCmd : l.shortcutKeyCtrl}+${l.shortcutKeyShift}+S';

/// The shortcuts of the screen: copy and paste only with the platform modifier (Cmd on Apple,
/// Ctrl+Shift elsewhere, so Ctrl+C and Ctrl+V stay with the shell, 15 23.4), and "Read screen"
/// ([terminalReadScreenKeys]). The remaining shortcuts of the app come in through
/// [TerminalScreenView.shortcuts] (M4-36).
Map<ShortcutActivator, Intent> terminalShortcuts(TargetPlatform platform) {
  final apple = _apple(platform);
  return {
    SingleActivator(
      LogicalKeyboardKey.keyS,
      meta: apple,
      control: !apple,
      shift: true,
    ): const ReadScreenIntent(),
    SingleActivator(
      LogicalKeyboardKey.keyC,
      meta: apple,
      control: !apple,
      shift: !apple,
    ): CopySelectionTextIntent.copy,
    SingleActivator(
      LogicalKeyboardKey.keyV,
      meta: apple,
      control: !apple,
      shift: !apple,
    ): const GuardedPasteIntent(),
  };
}

/// Whether the screen reads only the hardware keyboard on [platform]: the Windows app, whose
/// embedder refuses the text input client of xterm 4.0.0 (it names no view). Elsewhere the
/// client stays, so dead keys, input methods and the soft keyboard keep working (D-M4-36-10);
/// also in a browser on Windows ([web], where the platform is the browser's system).
bool hardwareKeyboardOnlyOn(TargetPlatform platform, {bool web = kIsWeb}) =>
    !web && platform == TargetPlatform.windows;

/// The family of the terminal font: JetBrains Mono, bundled with this package (`fonts/`,
/// `fonts/MANIFEST.json`, docs/decisions.d/FIX-terminal-font.md).
///
/// Flutter registers the fonts of a dependency as `packages/<package>/<family>`, the name the
/// apps (desktop, phone, web console) resolve. xterm measures its cell from the first family
/// that resolves (the width of `m`), so this name must resolve on every platform: a name that
/// does not (the plain `Atkinson Hyperlegible Mono` of `DsType.code`) let macOS fall back to
/// the proportional system font, and the cell of its wide `m` spread every line apart.
const String terminalFontFamily = 'packages/terminal_ui/JetBrains Mono';

/// The fallbacks behind [terminalFontFamily], only for characters the bundled font lacks
/// (CJK, emoji): system monospace fonts of macOS and iOS, Windows, Android and Linux, then the
/// emoji fonts. The cell width never comes from them.
const List<String> terminalFontFallback = [
  'Menlo',
  'Cascadia Mono',
  'Consolas',
  'Noto Sans Mono',
  'Droid Sans Mono',
  'monospace',
  'Apple Color Emoji',
  'Segoe UI Emoji',
  'Noto Color Emoji',
];

/// The text style of the grid at [fontSize]: the bundled [terminalFontFamily] with the line
/// height of xterm (1.2) and no letter spacing, so a cell is one glyph advance wide.
///
/// ```dart
/// TerminalView(terminal, textStyle: terminalTextStyle(14));
/// ```
TerminalStyle terminalTextStyle(double fontSize) => TerminalStyle(
  fontSize: fontSize,
  fontFamily: terminalFontFamily,
  fontFamilyFallback: terminalFontFallback,
);

/// The screen of [controller] with the renderer, the semantics and the link handling.
///
/// [fontSize] is `client.terminal.font_size_default` or the size the person chose
/// (01 8); [readClipboard] defaults to the system clipboard and exists for tests. On iOS and
/// Android the soft keyboard goes through [TerminalTextInput] (no suggestions, no learning,
/// D-M5-12-2). [touch] adds the explicit copy and paste of a touch screen (01 screen M8): a
/// long press selects, and while a selection exists "Copy" and "Paste" show over the screen.
class TerminalScreenView extends StatefulWidget {
  /// Creates the view.
  const TerminalScreenView({
    super.key,
    required this.controller,
    required this.fontSize,
    this.readClipboard,
    this.autofocus = false,
    this.shortcuts = const {},
    this.touch = false,
  });

  /// The controller of the tab.
  final TerminalController controller;

  /// The font size in logical pixels.
  final double fontSize;

  /// Reads the text of the clipboard; null uses [Clipboard.getData].
  final Future<String?> Function()? readClipboard;

  /// Whether the screen takes the focus when it appears.
  final bool autofocus;

  /// Further shortcuts of the app, handled by the renderer before it sends a key to the shell;
  /// copy and paste of [terminalShortcuts] win over a stroke given here.
  final Map<ShortcutActivator, Intent> shortcuts;

  /// Whether the screen offers "Copy" and "Paste" for a selection made by touch.
  final bool touch;

  @override
  State<TerminalScreenView> createState() => _TerminalScreenViewState();
}

class _TerminalScreenViewState extends State<TerminalScreenView>
    with SingleTickerProviderStateMixin {
  final GlobalKey<TerminalViewState> _view = GlobalKey();
  // The selection, the focus and the scroll position of the view; the marks painter follows
  // them (D-M4-35-18).
  final xterm.TerminalController _selection = xterm.TerminalController();
  final FocusNode _focus = FocusNode(debugLabel: 'terminal');
  final ScrollController _scroll = ScrollController();
  final _Pulse _terminalChanged = _Pulse();
  final GlobalKey<TerminalTextInputState> _input = GlobalKey();
  Terminal? _watched;
  String? _hoverTarget;
  Offset? _down;

  // The drag of the mouse that scrolls at the edges and the shift click (ticket
  // FIX-drag-select-autoscroll).
  late final TerminalMouseSelection _mouse = TerminalMouseSelection(
    view: _view,
    controller: _selection,
    scroll: _scroll,
    terminal: () => _c.screen.terminal,
    vsync: this,
  );

  TerminalController get _c => widget.controller;

  @override
  void initState() {
    super.initState();
    _c.screen.onTextInsert = _insert;
    _c.screen.onReveal = _reveal;
    if (terminalPerfHooksEnabled) _drawn = TerminalFrameReporter.attach(_c);
  }

  // Test-only (brief M4-38, 15 19): reports the frame after new output to the probe of the
  // performance level; never created without the define TERMINAL_PERF_HOOKS.
  TerminalFrameReporter? _drawn;

  @override
  void didUpdateWidget(TerminalScreenView oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.controller, widget.controller)) {
      if (oldWidget.controller.screen.onTextInsert == _insert) {
        oldWidget.controller.screen.onTextInsert = null;
      }
      if (oldWidget.controller.screen.onReveal == _reveal) {
        oldWidget.controller.screen.onReveal = null;
      }
      _c.screen.onTextInsert = _insert;
      _c.screen.onReveal = _reveal;
      _drawn?.detach();
      if (terminalPerfHooksEnabled) _drawn = TerminalFrameReporter.attach(_c);
    }
  }

  @override
  void dispose() {
    if (_c.screen.onTextInsert == _insert) _c.screen.onTextInsert = null;
    if (_c.screen.onReveal == _reveal) _c.screen.onReveal = null;
    _drawn?.detach();
    _watched?.removeListener(_terminalChanged.fire);
    _terminalChanged.dispose();
    _mouse.dispose();
    _selection.dispose();
    _focus.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _watch(Terminal terminal) {
    if (identical(terminal, _watched)) return;
    _watched?.removeListener(_terminalChanged.fire);
    _watched = terminal..addListener(_terminalChanged.fire);
  }

  // The jump of the search (TerminalScreen.revealLine): the line goes to the top of the view,
  // or as far as the scrollback allows, and is selected, so the marks painter shows it.
  void _reveal(int line) {
    final terminal = _c.screen.terminal;
    final view = _view.currentState;
    if (line < 0 || line >= terminal.buffer.lines.length || view == null) {
      return;
    }
    if (_scroll.hasClients) {
      final position = _scroll.position;
      final target = (line * view.renderTerminal.lineHeight).clamp(
        position.minScrollExtent,
        position.maxScrollExtent,
      );
      position.jumpTo(target);
    }
    _selection.setSelection(
      terminal.buffer.createAnchor(0, line),
      terminal.buffer.createAnchor(terminal.viewWidth, line),
    );
  }

  TerminalGeometry? _geometry() {
    final view = _view.currentState;
    if (view == null || view.context.findRenderObject() == null) return null;
    final render = view.renderTerminal;
    if (!render.hasSize) return null;
    // xterm paints a cell at column times cell width, without the left padding that its
    // getOffset adds, and at getOffset's row position.
    return _Geometry(
      render.cellSize,
      (cell) =>
          Offset(cell.x * render.cellSize.width, render.getOffset(cell).dy),
    );
  }

  @override
  Widget build(BuildContext context) {
    final l = dsL10n(context);
    final c = context.dsColors;
    final platform = defaultTargetPlatform;
    final private = privateTextInputOn(platform);
    return ListenableBuilder(
      listenable: _c.screen,
      builder: (context, _) {
        final terminal = _c.screen.terminal;
        _watch(terminal);
        final textStyle = terminalTextStyle(widget.fontSize);
        return Actions(
          actions: {
            GuardedPasteIntent: CallbackAction<GuardedPasteIntent>(
              onInvoke: (_) => _paste(),
            ),
            ReadScreenIntent: CallbackAction<ReadScreenIntent>(
              onInvoke: (_) => readScreen(context, _c.screen),
            ),
          },
          child: Stack(
            children: [
              Positioned.fill(
                child: MouseRegion(
                  onHover: _hover,
                  onExit: (_) => _setHover(null),
                  // xterm 4.0.0 never calls TerminalView.onTapUp (its gesture detector drops
                  // the callback), so a click on a link is detected here, outside the gesture
                  // arena, without taking anything from the renderer.
                  child: Listener(
                    onPointerDown: (e) {
                      _down = e.localPosition;
                      // A drag with the mouse is no tap, so xterm would not focus the screen,
                      // and the copy keys of the selection would go elsewhere.
                      if (e.kind == PointerDeviceKind.mouse) {
                        _focus.requestFocus();
                      }
                      _mouse.down(e);
                    },
                    onPointerMove: _mouse.move,
                    onPointerUp: (e) {
                      _mouse.up();
                      _up(e);
                    },
                    onPointerCancel: (_) => _mouse.up(),
                    child: TerminalScreenSemantics(
                      screen: _c.screen,
                      readScreenKeys: terminalReadScreenKeys(
                        platform,
                        dsL10n(context),
                      ),
                      child: _privateInput(
                        private,
                        TerminalView(
                          terminal,
                          key: _view,
                          controller: _selection,
                          focusNode: _focus,
                          scrollController: _scroll,
                          theme: buildTerminalTheme(c),
                          textStyle: textStyle,
                          autofocus: widget.autofocus,
                          // Windows reads the hardware keyboard only (D-M4-36-10); on the
                          // phones the soft keyboard goes through the private client
                          // (D-M5-12-2).
                          hardwareKeyboardOnly:
                              hardwareKeyboardOnlyOn(platform) || private,
                          shortcuts: {
                            ...widget.shortcuts,
                            ...terminalShortcuts(platform),
                          },
                        ),
                      ),
                    ),
                  ),
                ),
              ),
              // The cursor and the selection, opaque in the token pairings; xterm paints
              // them transparent (D-M4-35-18).
              Positioned.fill(
                child: IgnorePointer(
                  child: CustomPaint(
                    painter: TerminalMarksPainter(
                      terminal: terminal,
                      geometry: _geometry,
                      selection: () => _selection.selection,
                      focused: () => _focus.hasFocus,
                      colors: terminalMarkColors(c),
                      textStyle: textStyle,
                      textScaler: MediaQuery.textScalerOf(context),
                      devicePixelRatio: MediaQuery.devicePixelRatioOf(context),
                      repaint: Listenable.merge([
                        _terminalChanged,
                        _selection,
                        _focus,
                        _scroll,
                      ]),
                    ),
                  ),
                ),
              ),
              if (widget.touch)
                Positioned(
                  top: DsSpace.s4,
                  right: DsSpace.s4,
                  child: ListenableBuilder(
                    listenable: _selection,
                    builder: (context, _) => _selection.selection == null
                        ? const SizedBox.shrink()
                        : Wrap(
                            spacing: DsSpace.s4,
                            children: [
                              DsButton(
                                key: const ValueKey('terminal.copy'),
                                label: l.terminalSelectionCopy,
                                style: DsButtonStyle.secondary,
                                onPressed: () => unawaited(_copy()),
                              ),
                              DsButton(
                                key: const ValueKey('terminal.paste'),
                                label: l.terminalSelectionPaste,
                                style: DsButtonStyle.secondary,
                                onPressed: () {
                                  _selection.clearSelection();
                                  unawaited(_paste());
                                },
                              ),
                            ],
                          ),
                  ),
                ),
              if (_hoverTarget case final target?)
                Positioned(
                  left: DsSpace.s8,
                  bottom: DsSpace.s8,
                  child: IgnorePointer(
                    child: DecoratedBox(
                      decoration: BoxDecoration(
                        color: c.surfaceOverlay,
                        borderRadius: BorderRadius.circular(DsRadius.sm),
                        border: Border.all(color: c.borderDefault),
                      ),
                      child: Padding(
                        padding: const EdgeInsets.all(DsSpace.s4),
                        child: Text(
                          l.terminalLinkHover(target),
                          style: dsTextStyle(DsType.codeSm)
                              .copyWith(color: c.textPrimary),
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        );
      },
    );
  }

  void _up(PointerUpEvent event) {
    final down = _down;
    _down = null;
    final view = _view.currentState;
    if (down == null || view == null) return;
    if ((event.localPosition - down).distance > kTouchSlop) return;
    // A tap on a phone brings the soft keyboard back after the person closed it.
    _input.currentState?.show();
    unawaited(_tap(view.renderTerminal.getCellOffset(event.localPosition)));
  }

  Widget _privateInput(bool private, Widget view) => private
      ? TerminalTextInput(
          key: _input,
          focusNode: _focus,
          terminal: () => _c.screen.terminal,
          child: view,
        )
      : view;

  // Copying only by the person (15 23.4): the selected text goes to the clipboard, nowhere
  // else, and the selection ends.
  Future<void> _copy() async {
    final range = _selection.selection;
    if (range == null) return;
    final text = _c.screen.textOf(range);
    _selection.clearSelection();
    await Clipboard.setData(ClipboardData(text: text));
  }

  void _hover(PointerHoverEvent event) {
    final view = _view.currentState;
    if (view == null) return;
    final offset = view.renderTerminal.getCellOffset(event.localPosition);
    _setHover(_c.screen.linkAt(offset)?.target);
  }

  void _setHover(String? target) {
    if (target == _hoverTarget) return;
    setState(() => _hoverTarget = target);
  }

  Future<void> _tap(CellOffset offset) async {
    final link = _c.screen.linkAt(offset);
    if (link == null) return;
    final open = await showDialog<bool>(
      context: context,
      builder: (_) => LinkConfirmDialog(target: link.target),
    );
    if (open == true) await _c.openLink(link.target);
  }

  Future<void> _paste() async {
    final read = widget.readClipboard;
    final text = read != null
        ? await read()
        : (await Clipboard.getData(Clipboard.kTextPlain))?.text;
    if (text == null || text.isEmpty || !mounted) return;
    await _guardedPaste(text);
  }

  // The paste guard of 15 23.4 for the clipboard and for text the soft keyboard inserts.
  Future<void> _guardedPaste(String text) async {
    final clean = sanitizePaste(text);
    if (clean.isEmpty || !await confirmPaste(context, clean)) return;
    if (mounted) _c.screen.paste(clean);
  }

  void _insert(String text) {
    if (mounted) unawaited(_guardedPaste(text));
  }
}

/// Turns xterm's own listener callbacks into a [Listenable] for the marks painter.
final class _Pulse extends ChangeNotifier {
  void fire() => notifyListeners();
}

final class _Geometry implements TerminalGeometry {
  _Geometry(this.cellSize, this._offsetOf);

  @override
  final Size cellSize;

  final Offset Function(CellOffset cell) _offsetOf;

  @override
  Offset offsetOf(CellOffset cell) => _offsetOf(cell);
}
