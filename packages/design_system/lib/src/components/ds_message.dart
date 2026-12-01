// SPDX-License-Identifier: Apache-2.0

/// A message of a thread with all variants of components.md section 1.
library;

import 'package:flutter/material.dart';
import 'package:markdown/markdown.dart' as md;

import '../generated/design_tokens.g.dart';
import '../icons/ds_icon.dart';
import '../theme/ds_theme.dart';
import 'ds_clip_to_height.dart';
import 'ds_common.dart';
import 'ds_focus_ring.dart';
import 'ds_list_selection.dart';
import 'ds_thread_row.dart';
import 'ds_trigger_state.dart';
import 'markdown/ds_markdown.dart';
import 'view_models.dart';

/// An action of the hover bar of a message (Reply, React, Edit, Pin, More).
@immutable
final class DsMessageAction {
  /// Creates the action.
  const DsMessageAction({
    required this.glyph,
    required this.label,
    required this.onPressed,
  });

  /// The icon.
  final DsGlyph glyph;

  /// The label from `l10n` (tooltip and semantics).
  final String label;

  /// Runs the action.
  final VoidCallback onPressed;
}

/// A post in a thread (`messages`) from a person, agent, app, import or the system.
///
/// Layout (M5-17): the avatar sits in the gutter `density.message-gutter` beside the content
/// where the gutter holds it; in the density `touch` (the phone, gutter 0) the content uses the
/// full width and a small avatar (`size.avatar-sm`) leads the header line of a group's first
/// message.
///
/// Variants (components.md section 1): text, continuation ([isContinuation], computed by the
/// caller from `ui.message_group_window`: no avatar and header), voice, live box anchor
/// ([liveBox] at this position), card ([components] on `color.surface.raised`, which draws the
/// agent text below its header, so the content is not drawn a second time),
/// system line, mention (tint `color.attention.subtle` and spine), sending, failed (reason with
/// Resend, Edit, Discard), edited ("(edited)") and deleted ("Message deleted", no hover bar).
///
/// The content renders through [DsMarkdown]; over [collapseLines] lines
/// (`ui.message_collapse_lines`) it is collapsed with "Show more". The hover bar shows
/// [actions] on hover and while focus is inside the message: focus the message, then Tab.
/// Agents, apps, imports and the system get an origin badge after the name (SEC-OUT-3).
/// Foreign names are isolated in the visual text (SEC-IN-4) and plain in the semantics label
/// "{Mentions you}, {Name}, {Time}, {Text}".
///
/// ```dart
/// DsMessage(data, collapseLines: config.messageCollapseLines, onOpenLink: open,
///     actions: [DsMessageAction(glyph: DsIcons.actionReply, label: l.messageActionReply,
///     onPressed: reply)])
/// ```
class DsMessage extends StatefulWidget {
  /// Creates the message of [data].
  const DsMessage(
    this.data, {
    super.key,
    required this.collapseLines,
    required this.onOpenLink,
    this.isContinuation = false,
    this.actions = const [],
    this.liveBox,
    this.components,
    this.attachments,
    this.onResend,
    this.onEdit,
    this.onDiscard,
    this.onPlayVoice,
    this.onTriggerTap,
    this.selectable = false,
  });

  /// The message.
  final DsMessageData data;

  /// `ui.message_collapse_lines`: rendered lines before the content collapses.
  final int collapseLines;

  /// Opens an activated link of the content.
  final void Function(Uri) onOpenLink;

  /// Whether the message continues the group of the previous one.
  final bool isContinuation;

  /// The hover bar.
  final List<DsMessageAction> actions;

  /// The live box of `kind = run`.
  final Widget? liveBox;

  /// The components of `kind = card` ([DsMessageComponents]).
  final Widget? components;

  /// Resolves server file references of images in the content.
  final DsAttachmentResolver? attachments;

  /// Resend of a failed message.
  final VoidCallback? onResend;

  /// Edit of a failed message.
  final VoidCallback? onEdit;

  /// Discard of a failed message.
  final VoidCallback? onDiscard;

  /// Play or pause of a voice message.
  final VoidCallback? onPlayVoice;

  /// Tap on the trigger state (jumps to the live box).
  final VoidCallback? onTriggerTap;

  /// Whether the content joins the mouse selection of the list the message is a row of (a
  /// [DsListSelection] above, the message inside a [DsSelectableRow]; 01 6.15, R-PR-29;
  /// brief M4-50, ticket FIX-drag-select-autoscroll). False, or without such a list, the
  /// content is not selectable, as on the phone, where a long press opens the message menu.
  ///
  /// Only the rendered content is selectable: the header, the reply line, "Show more",
  /// reactions and the hover bar are not. The selection shows no menu of its own on a right
  /// click; the caller's message menu offers the copy of the selected text, and Cmd+C (Ctrl+C)
  /// copies it as plain text in the structure of the message.
  final bool selectable;

  @override
  State<DsMessage> createState() => DsMessageState();
}

/// State of [DsMessage]: hover, focus and the collapse.
class DsMessageState extends State<DsMessage> {
  final FocusNode _self = FocusNode(debugLabel: 'message');
  bool _hover = false;
  bool _within = false;
  bool _expanded = false;

  /// Whether the message itself has the focus.
  @visibleForTesting
  bool get focusedMessage => _self.hasPrimaryFocus;

  /// The row background: the mention tint or none.
  @visibleForTesting
  Color? get background => widget.data.mentionsMe && !widget.data.deleted
      ? context.dsColors.attentionSubtle
      : null;

  @override
  void dispose() {
    _self.dispose();
    super.dispose();
  }

  /// Block elements whose neighbors the label separates with a space, so list items and
  /// table cells are not read as one word.
  static const _blocks = {
    'p',
    'li',
    'ul',
    'ol',
    'blockquote',
    'pre',
    'hr',
    'table',
    'thead',
    'tbody',
    'tr', //
    'td', 'th', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
  };

  static String _plainNode(md.Node node) {
    if (node is md.Text) return node.text;
    if (node is! md.Element) return '';
    if (node.tag == 'img') return node.attributes['alt'] ?? '';
    final out = StringBuffer();
    md.Node? previous;
    for (final child in node.children ?? const <md.Node>[]) {
      final block =
          (child is md.Element && _blocks.contains(child.tag)) ||
          (previous is md.Element && _blocks.contains(previous.tag));
      if (previous != null && block) out.write(' ');
      out.write(_plainNode(child));
      previous = child;
    }
    return out.toString();
  }

  // The content parsed once per text: the label and the renderer read the same nodes, and a
  // rebuild for hover or focus parses nothing (design-system-19).
  String? _parsedContent;
  DsMarkdownDocument? _parsed;
  String _parsedPlain = '';

  /// The parsed [DsMessageData.content], parsed again only when the text changed.
  DsMarkdownDocument _document(String content) {
    if (_parsed == null || _parsedContent != content) {
      final document = DsMarkdownDocument.parse(content);
      _parsed = document;
      _parsedContent = content;
      _parsedPlain = _plainNode(md.Element('root', document.blocks))
          .replaceAll(RegExp(r'\s+'), ' ')
          .trim();
    }
    return _parsed!;
  }

  String _plain(String content) {
    _document(content);
    return _parsedPlain;
  }

  // The renderer of the last build; reused while its inputs are the same, so Flutter skips
  // its subtree when only hover or focus changed.
  DsMarkdown? _markdown;
  DsMarkdownDocument? _markdownDocument;

  DsMarkdown _markdownOf(DsMarkdownDocument document, TextStyle style) {
    final d = widget.data;
    final last = _markdown;
    if (last != null &&
        identical(_markdownDocument, document) &&
        last.style == style &&
        last.onOpenLink == widget.onOpenLink &&
        last.attachments == widget.attachments &&
        last.mentionHandles == d.mentionHandles) {
      return last;
    }
    _markdownDocument = document;
    return _markdown = DsMarkdown.document(
      document,
      onOpenLink: widget.onOpenLink,
      attachments: widget.attachments,
      style: style,
      mentionHandles: d.mentionHandles,
    );
  }

  String _label(BuildContext context) {
    final l = dsL10n(context);
    final d = widget.data;
    final text = switch (d) {
      _ when d.deleted => l.messageDeleted,
      _ when d.kind == DsMessageKind.system => _systemText(
        context,
        isolate: false,
      ),
      _ when d.content.isEmpty && d.voice?.transcript != null =>
        d.voice!.transcript!,
      // The card body reads the agent text after its server header (SEC-OUT-4); the
      // message label must not read it first.
      _ when d.kind == DsMessageKind.card && widget.components != null => '',
      _ => _plain(d.content),
    };
    final label = text.isEmpty
        ? '${d.authorName}, ${d.timeLabel}'
        : l.messageSemanticsLabel(d.authorName, d.timeLabel, text);
    return d.mentionsMe ? '${l.messageMentionsYou}, $label' : label;
  }

  String _systemText(BuildContext context, {required bool isolate}) {
    final l = dsL10n(context);
    final d = widget.data;
    final name = d.systemName ?? d.authorName;
    return switch (d.systemCode) {
      'thread.reopened' => l.messageSystemThreadReopened(
        isolate ? dsIsolate(name) : name,
      ),
      'agent_session.resume_failed' => l.messageSystemResumeFailed,
      _ => l.messageSystemUnknown(d.systemCode ?? ''),
    };
  }

  String? _originBadge(BuildContext context) {
    final l = dsL10n(context);
    return switch (widget.data.origin) {
      DsMessageOrigin.agent => l.messageOriginAgent,
      DsMessageOrigin.app => l.messageOriginApp,
      DsMessageOrigin.import => l.messageOriginImport,
      DsMessageOrigin.system ||
      DsMessageOrigin.unknown => l.messageOriginSystem,
      DsMessageOrigin.human => null,
    };
  }

  @override
  Widget build(BuildContext context) {
    final d = widget.data;
    if (d.kind == DsMessageKind.system && !d.deleted) return _system(context);
    final colors = context.dsColors;
    final density = context.dsDensity;
    final showBar =
        !d.deleted && widget.actions.isNotEmpty && (_hover || _within);
    // `density.message-gutter` (brief M5-17): where the gutter holds the avatar the avatar
    // sits in it beside the content; a narrower gutter (the phone's 0) gives the content the
    // full width and a small avatar leads the header line instead.
    final gutter = density.messageGutter;
    final inline = gutter < DsSize.avatarMd + DsSpace.s12;

    final body = <Widget>[
      if (!widget.isContinuation)
        _header(
          context,
          avatar: inline
              ? DsAvatar(
                  name: d.authorName,
                  origin: d.origin,
                  size: DsSize.avatarSm,
                  teamMember: d.authorVia != null,
                )
              : null,
        ),
      if (d.replyToName != null && !d.deleted) _reply(context),
      ..._content(context),
      if (d.attachmentNames.isNotEmpty && !d.deleted) _attachments(context),
      if (d.reactions.isNotEmpty && !d.deleted) _reactions(context),
      if (d.delivery != DsDelivery.sent) _delivery(context),
    ];

    Widget row = Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!inline) ...[
          if (widget.isContinuation)
            const SizedBox(width: DsSize.avatarMd)
          else
            DsAvatar(
              name: d.authorName,
              origin: d.origin,
              teamMember: d.authorVia != null,
            ),
          SizedBox(width: gutter - DsSize.avatarMd),
        ] else if (gutter > 0)
          SizedBox(width: gutter),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: body,
          ),
        ),
        // A continuation has no header, but a triggering message always shows its state
        // (01 6.3); it moves to the end of the row.
        if (widget.isContinuation && d.triggerState != null) ...[
          const SizedBox(width: DsSpace.s8),
          DsTriggerStateIcon(
            state: d.triggerState!,
            reason: d.triggerReason,
            onTap: widget.onTriggerTap,
          ),
        ],
      ],
    );
    if (d.delivery == DsDelivery.sending || d.delivery == DsDelivery.delayed) {
      // Reduced opacity marks the unconfirmed message; the line "Sending" says it in text.
      row = Opacity(opacity: _sendingOpacity, child: row);
    }

    final focused = _self.hasPrimaryFocus;
    return MouseRegion(
      onEnter: (_) => setState(() => _hover = true),
      onExit: (_) => setState(() => _hover = false),
      child: Focus(
        canRequestFocus: false,
        skipTraversal: true,
        onFocusChange: (has) => setState(() => _within = has),
        // The message draws its own ring; DsFocusRing draws none around it.
        child: DsDrawsFocusRing(
          child: Focus(
            focusNode: _self,
            onFocusChange: (_) => setState(() {}),
            child: Container(
              constraints: const BoxConstraints(
                maxWidth: DsLayout.messageMaxWidth,
              ),
              padding: EdgeInsets.symmetric(
                horizontal: DsSpace.s8,
                vertical: density.messagePadY,
              ),
              decoration: BoxDecoration(
                color: background,
                border: Border(
                  left: BorderSide(
                    color: background != null
                        ? colors.attentionBorder
                        : Colors.transparent,
                    width: DsBorderWidth.spine,
                  ),
                ),
              ),
              // Always a decoration, so a focus change never changes the widget structure (a
              // rebuilt subtree would drop the focus of the hover bar).
              foregroundDecoration: BoxDecoration(
                border: focused
                    ? Border.all(
                        color: context.dsAccent.focusRing,
                        width: DsBorderWidth.focus,
                      )
                    : null,
                borderRadius: BorderRadius.circular(DsRadius.sm),
              ),
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Semantics(
                    container: true,
                    explicitChildNodes: true,
                    label: _label(context),
                    child: row,
                  ),
                  if (showBar)
                    PositionedDirectional(
                      top: 0,
                      end: 0,
                      child: _HoverBar(actions: widget.actions),
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  /// The opacity of an unconfirmed message; one step of the motion-free state change, kept
  /// high enough that the text keeps its contrast.
  static const double _sendingOpacity = 0.85;

  Widget _system(BuildContext context) {
    final colors = context.dsColors;
    final style = dsTextStyle(DsType.caption)
        .copyWith(color: colors.textSecondary);
    return Semantics(
      container: true,
      label: _label(context),
      excludeSemantics: true,
      child: Padding(
        padding: EdgeInsets.symmetric(
          horizontal: DsSpace.s8,
          vertical: context.dsDensity.messagePadY,
        ),
        child: Row(
          children: [
            DsIcon(
              DsIcons.stateInfo,
              size: DsIconSizeRole.sm,
              color: colors.textSecondary,
              decorative: true,
            ),
            const SizedBox(width: DsSpace.s8),
            Expanded(
              child: Text(_systemText(context, isolate: true), style: style),
            ),
            Text(widget.data.timeLabel, style: style),
          ],
        ),
      ),
    );
  }

  /// The header line: [avatar] (the small one of a narrow gutter, brief M5-17) or none, the
  /// name, the origin badge, the time and the trigger state.
  Widget _header(BuildContext context, {Widget? avatar}) {
    final colors = context.dsColors;
    final d = widget.data;
    final badge = _originBadge(context);
    // Name and time are in the message label already; the badge and the trigger state add
    // to it as their own parts.
    return Padding(
      padding: const EdgeInsets.only(bottom: DsSpace.s2),
      child: Wrap(
        spacing: DsSpace.s6,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          ?avatar,
          ExcludeSemantics(
            child: Text(
              dsIsolate(d.authorName),
              style: dsTextStyle(DsType.label)
                  .copyWith(color: colors.textPrimary),
            ),
          ),
          if (badge != null)
            DsBadge(
              text: badge,
              background: colors.surfaceSunken,
              foreground: colors.textSecondary,
            ),
          // A team member's agent, small after the badge (FIX-TEAM-MEMBER-AUTHOR-DISPLAY).
          if (d.authorVia case final via?)
            Text(
              dsL10n(context).messageAuthorVia(dsIsolate(via)),
              style: dsTextStyle(DsType.caption)
                  .copyWith(color: colors.textSecondary),
            ),
          ExcludeSemantics(
            child: Text(
              d.timeLabel,
              style: dsTextStyle(DsType.caption)
                  .copyWith(color: colors.textSecondary),
            ),
          ),
          if (d.triggerState != null)
            DsTriggerStateIcon(
              state: d.triggerState!,
              reason: d.triggerReason,
              onTap: widget.onTriggerTap,
            ),
        ],
      ),
    );
  }

  Widget _reply(BuildContext context) {
    final colors = context.dsColors;
    final d = widget.data;
    return Semantics(
      container: true,
      label: dsL10n(context).messageReplyTo(d.replyToName!),
      excludeSemantics: true,
      child: Container(
        margin: const EdgeInsets.only(bottom: DsSpace.s4),
        padding: const EdgeInsets.only(left: DsSpace.s8),
        decoration: BoxDecoration(
          border: Border(
            left: BorderSide(
              color: colors.borderDefault,
              width: DsBorderWidth.spine,
            ),
          ),
        ),
        child: Text(
          '${dsIsolate(d.replyToName!)}: ${d.replyExcerpt ?? ''}',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: dsTextStyle(DsType.caption)
              .copyWith(color: colors.textSecondary),
        ),
      ),
    );
  }

  List<Widget> _content(BuildContext context) {
    final l = dsL10n(context);
    final colors = context.dsColors;
    final d = widget.data;
    if (d.deleted) {
      return [
        Text(
          l.messageDeleted,
          style: dsTextStyle(DsType.bodySm)
              .copyWith(color: colors.textMuted, fontStyle: FontStyle.italic),
        ),
      ];
    }
    final out = <Widget>[];
    if (d.kind == DsMessageKind.voice && d.voice != null) {
      out.add(_voice(context));
    }
    // A card draws its agent text inside [components], below the header built from server
    // fields (SEC-OUT-4); drawing it here too would put agent text above that header.
    final cardBody = d.kind == DsMessageKind.card && widget.components != null;
    if (d.content.isNotEmpty && !cardBody) {
      final style = dsTextStyle(DsType.body).copyWith(
        color: colors.textPrimary,
        fontSize: context.dsDensity.messageFontSize,
      );
      // The content keeps its own semantics, so links and the copy button of code blocks
      // stay reachable for screen readers below the message label.
      Widget markdown = _markdownOf(_document(d.content), style);
      if (widget.selectable) {
        // The selection of the list above (01 6.15 item 1): it spans messages and scrolls
        // the list while a drag is held beyond its edge.
        markdown = DsSelectableContent(child: markdown);
      }
      out.add(
        _expanded
            ? markdown
            : DsCollapsible(
                maxLines: widget.collapseLines,
                lineStyle: style,
                onExpand: () => setState(() => _expanded = true),
                child: markdown,
              ),
      );
    }
    if (d.edited) {
      out.add(
        Text(
          l.messageEdited,
          style: dsTextStyle(DsType.caption).copyWith(color: colors.textMuted),
        ),
      );
    }
    if (d.kind == DsMessageKind.run && widget.liveBox != null) {
      out.add(
        Padding(
          padding: const EdgeInsets.only(top: DsSpace.s4),
          child: widget.liveBox,
        ),
      );
    }
    if (d.kind == DsMessageKind.card && widget.components != null) {
      out.add(
        Container(
          margin: const EdgeInsets.only(top: DsSpace.s4),
          padding: const EdgeInsets.all(DsSpace.s12),
          decoration: BoxDecoration(
            color: colors.surfaceRaised,
            border: Border.all(
              color: colors.borderSubtle,
              width: DsBorderWidth.hairline,
            ),
            borderRadius: BorderRadius.circular(DsRadius.md),
          ),
          child: widget.components,
        ),
      );
    }
    return out;
  }

  Widget _voice(BuildContext context) {
    final l = dsL10n(context);
    final colors = context.dsColors;
    final v = widget.data.voice!;
    return Padding(
      padding: const EdgeInsets.only(bottom: DsSpace.s4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Row(
            children: [
              DsTappable(
                onTap: widget.onPlayVoice,
                label: v.playing ? l.messageVoicePause : l.messageVoicePlay,
                radius: DsRadius.pill,
                excludeChildSemantics: true,
                child: Center(
                  widthFactor: 1,
                  heightFactor: 1,
                  child: DsIcon(
                    v.playing ? DsIcons.actionStop : DsIcons.actionVoice,
                    color: context.dsAccent.accentFg,
                    decorative: true,
                  ),
                ),
              ),
              const SizedBox(width: DsSpace.s8),
              Expanded(
                child: LinearProgressIndicator(
                  value: v.progress.clamp(0, 1).toDouble(),
                  color: context.dsAccent.accentFg,
                  backgroundColor: colors.surfaceSunken,
                ),
              ),
              const SizedBox(width: DsSpace.s8),
              Text(
                dsFormat(context).elapsed(v.duration),
                style: dsTextStyle(DsType.codeSm)
                    .copyWith(color: colors.textSecondary),
              ),
            ],
          ),
          Text(
            v.transcript ?? l.messageVoiceTranscriptPending,
            style: dsTextStyle(DsType.bodySm).copyWith(
              color: v.transcript == null
                  ? colors.textMuted
                  : colors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }

  Widget _attachments(BuildContext context) {
    final l = dsL10n(context);
    final colors = context.dsColors;
    return Padding(
      padding: const EdgeInsets.only(top: DsSpace.s4),
      child: Wrap(
        spacing: DsSpace.s4,
        runSpacing: DsSpace.s4,
        children: [
          for (final name in widget.data.attachmentNames)
            Semantics(
              container: true,
              label: l.messageAttachment(name),
              excludeSemantics: true,
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: DsSpace.s8,
                  vertical: DsSpace.s4,
                ),
                decoration: BoxDecoration(
                  color: colors.surfaceSunken,
                  borderRadius: BorderRadius.circular(DsRadius.sm),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    DsIcon(
                      DsIcons.actionAttach,
                      size: DsIconSizeRole.sm,
                      color: colors.textSecondary,
                      decorative: true,
                    ),
                    const SizedBox(width: DsSpace.s4),
                    Text(
                      dsIsolate(name),
                      style: dsTextStyle(DsType.bodySm)
                          .copyWith(color: colors.textPrimary),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _reactions(BuildContext context) {
    final l = dsL10n(context);
    final colors = context.dsColors;
    return Padding(
      padding: const EdgeInsets.only(top: DsSpace.s4),
      child: Wrap(
        spacing: DsSpace.s4,
        runSpacing: DsSpace.s4,
        children: [
          for (final r in widget.data.reactions)
            Semantics(
              container: true,
              label: l.messageReaction(r.count, r.emoji),
              selected: r.mine,
              excludeSemantics: true,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: DsSpace.s6),
                constraints: const BoxConstraints(
                  minHeight: DsSize.badgeHeight,
                ),
                decoration: BoxDecoration(
                  color: r.mine
                      ? context.dsAccent.accentSubtle
                      : colors.surfaceSunken,
                  border: Border.all(
                    color: r.mine
                        ? context.dsAccent.accentFg
                        : colors.borderSubtle,
                    width: DsBorderWidth.hairline,
                  ),
                  borderRadius: BorderRadius.circular(DsRadius.pill),
                ),
                child: Text(
                  '${r.emoji} ${dsFormat(context).count(r.count)}',
                  style: dsTextStyle(DsType.label)
                      .copyWith(color: colors.textPrimary),
                ),
              ),
            ),
        ],
      ),
    );
  }

  Widget _delivery(BuildContext context) {
    final l = dsL10n(context);
    final colors = context.dsColors;
    final d = widget.data;
    if (d.delivery == DsDelivery.sending || d.delivery == DsDelivery.delayed) {
      return Row(
        children: [
          DsIcon(
            DsIcons.triggerQueued,
            size: DsIconSizeRole.sm,
            color: colors.textSecondary,
            decorative: true,
          ),
          const SizedBox(width: DsSpace.s4),
          // Wraps instead of overflowing at a large text scale (01 8).
          Flexible(
            child: Text(
              d.delivery == DsDelivery.delayed
                  ? l.messageSendingDelayed
                  : l.messageSending,
              style: dsTextStyle(DsType.caption)
                  .copyWith(color: colors.textSecondary),
            ),
          ),
        ],
      );
    }
    Widget button(String label, VoidCallback? onTap) => DsTappable(
      onTap: onTap,
      label: label,
      excludeChildSemantics: true,
      child: Center(
        widthFactor: 1,
        heightFactor: 1,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: DsSpace.s6),
          child: Text(
            label,
            style: dsTextStyle(DsType.label)
                .copyWith(color: context.dsAccent.textLink),
          ),
        ),
      ),
    );
    return Padding(
      padding: const EdgeInsets.only(top: DsSpace.s4),
      child: Wrap(
        spacing: DsSpace.s4,
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              DsIcon(
                DsIcons.stateError,
                size: DsIconSizeRole.sm,
                color: colors.dangerFg,
                decorative: true,
              ),
              const SizedBox(width: DsSpace.s4),
              Flexible(
                child: Text(
                  d.failureText ?? '',
                  style: dsTextStyle(DsType.bodySm)
                      .copyWith(color: colors.dangerFg),
                ),
              ),
            ],
          ),
          button(l.messageResend, widget.onResend),
          button(l.messageEdit, widget.onEdit),
          button(l.messageDiscard, widget.onDiscard),
        ],
      ),
    );
  }
}

/// The hover bar of a message.
class _HoverBar extends StatelessWidget {
  const _HoverBar({required this.actions});

  final List<DsMessageAction> actions;

  @override
  Widget build(BuildContext context) {
    final colors = context.dsColors;
    return Container(
      decoration: BoxDecoration(
        color: colors.surfaceOverlay,
        border: Border.all(
          color: colors.borderSubtle,
          width: DsBorderWidth.hairline,
        ),
        borderRadius: BorderRadius.circular(DsRadius.md),
        boxShadow: context.dsElevation.menu,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (final a in actions)
            Tooltip(
              message: a.label,
              excludeFromSemantics: true,
              child: DsTappable(
                onTap: a.onPressed,
                label: a.label,
                excludeChildSemantics: true,
                child: Center(
                  widthFactor: 1,
                  heightFactor: 1,
                  child: Padding(
                    padding: const EdgeInsets.all(DsSpace.s4),
                    child: DsIcon(
                      a.glyph,
                      size: DsIconSizeRole.sm,
                      color: colors.textSecondary,
                      decorative: true,
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// The avatar of a message author: a person round, an agent as a rounded square
/// (`radius.md`), an app with a small badge; initials on a category tile chosen from the name.
/// A team member ([teamMember]) chooses from eight tiles instead of six, so the members of a
/// team channel, which are often one agent, rarely share a color (FIX-TEAM-MEMBER-AUTHOR-DISPLAY);
/// every other avatar keeps its six-tile color.
///
/// [size] is `size.avatar-md` beside the content, `size.avatar-sm` in the header line of a
/// narrow gutter (the phone, brief M5-17); the small one scales its initial down to fit.
class DsAvatar extends StatelessWidget {
  /// Creates the avatar of [name].
  const DsAvatar({
    super.key,
    required this.name,
    required this.origin,
    this.size = DsSize.avatarMd,
    this.teamMember = false,
  });

  /// The display name.
  final String name;

  /// Whether [name] is the handle of a team member, which picks from the eight tiles.
  final bool teamMember;

  /// The origin; decides the shape.
  final DsMessageOrigin origin;

  /// The edge length of the tile.
  final double size;

  /// The six tile categories of an avatar, in the order the name's code points pick from.
  @visibleForTesting
  static const List<DsCategory> tiles = [
    DsCategory.spruce,
    DsCategory.loch,
    DsCategory.heather,
    DsCategory.amber,
    DsCategory.moss,
    DsCategory.rowan,
  ];

  /// The eight tile categories of a team member: [tiles], then the two others.
  @visibleForTesting
  static const List<DsCategory> teamTiles = [
    ...tiles,
    DsCategory.gorse,
    DsCategory.granite,
  ];

  @override
  Widget build(BuildContext context) {
    final tiles = teamMember ? teamTiles : DsAvatar.tiles;
    final category =
        tiles[name.runes.fold<int>(0, (a, b) => a + b) % tiles.length];
    final roles = dsCategoryChip(context, category);
    final (bg, fg) = (roles.bg, roles.fg);
    final initial = name.trim().isEmpty
        ? '?'
        : String.fromCharCode(name.trim().runes.first).toUpperCase();
    final person = origin == DsMessageOrigin.human;
    final small = size < DsSize.avatarMd;
    final letter = Text(
      dsIsolate(initial),
      style: dsTextStyle(small ? DsType.caption : DsType.label)
          .copyWith(color: fg),
    );
    final tile = Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: bg,
        shape: person ? BoxShape.circle : BoxShape.rectangle,
        borderRadius: person
            ? null
            : BorderRadius.circular(small ? DsRadius.sm : DsRadius.md),
      ),
      // A scaled text (01 8) must not spill out of the small tile.
      child: small ? FittedBox(fit: BoxFit.scaleDown, child: letter) : letter,
    );
    return ExcludeSemantics(
      child: origin == DsMessageOrigin.app
          ? Stack(
              clipBehavior: Clip.none,
              children: [
                tile,
                PositionedDirectional(
                  end: -DsSpace.s2,
                  bottom: -DsSpace.s2,
                  child: Container(
                    width: DsSize.statusDot,
                    height: DsSize.statusDot,
                    decoration: BoxDecoration(
                      color: context.dsAccent.accentBg,
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: context.dsColors.surfaceCanvas,
                        width: DsBorderWidth.hairline,
                      ),
                    ),
                  ),
                ),
              ],
            )
          : tile,
    );
  }
}

/// Clips [child] to [maxLines] lines of [lineStyle] and shows "Show more" when it is taller
/// (`ui.message_collapse_lines`, 01 section 6.4).
///
/// The measure is the rendered height, so a long line that wraps counts as several lines;
/// the height scales with the text scaler.
class DsCollapsible extends StatefulWidget {
  /// Creates the collapse around [child].
  const DsCollapsible({
    super.key,
    required this.maxLines,
    required this.lineStyle,
    required this.onExpand,
    required this.child,
  });

  /// The number of lines shown while collapsed.
  final int maxLines;

  /// The style whose line height counts one line.
  final TextStyle lineStyle;

  /// Called by "Show more".
  final VoidCallback onExpand;

  /// The content.
  final Widget child;

  @override
  State<DsCollapsible> createState() => _DsCollapsibleState();
}

class _DsCollapsibleState extends State<DsCollapsible> {
  bool _overflows = false;

  @override
  Widget build(BuildContext context) {
    final scaler = MediaQuery.textScalerOf(context);
    final size = widget.lineStyle.fontSize ?? DsType.body.fontSize!;
    final line = scaler.scale(size) * (widget.lineStyle.height ?? 1);
    final maxHeight = line * widget.maxLines;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: [
        DsClipToHeight(
          maxHeight: maxHeight,
          onOverflow: (value) {
            if (value != _overflows) {
              WidgetsBinding.instance.addPostFrameCallback((_) {
                if (mounted) setState(() => _overflows = value);
              });
            }
          },
          child: widget.child,
        ),
        if (_overflows)
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: DsTappable(
              onTap: widget.onExpand,
              label: dsL10n(context).messageShowMore,
              excludeChildSemantics: true,
              child: Align(
                alignment: AlignmentDirectional.centerStart,
                widthFactor: 1,
                child: Text(
                  dsL10n(context).messageShowMore,
                  style: dsTextStyle(DsType.label)
                      .copyWith(color: context.dsAccent.textLink),
                ),
              ),
            ),
          ),
      ],
    );
  }
}
