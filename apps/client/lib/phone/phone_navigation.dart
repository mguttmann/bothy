// SPDX-License-Identifier: Apache-2.0

/// The tabs and navigation stacks of the phone (docs/spec/01-product.md 5.3 and 4;
/// docs/spec/15-client-architecture.md 11; brief M5-02 Design note 2; docs/decisions.d/
/// M5-02.md D-M5-02-3).
///
/// Pure functions: the router keeps the paths of 15 11, and these functions decide which tab
/// a path belongs to and which pages its tab shows below it. The phone shell keeps one
/// navigator per tab and the last path of each tab, so each tab keeps its stack.
library;

import 'package:domain/domain.dart';

import '../app/router.dart';

/// The tabs of the bottom tab bar, in their order (01 5.3 M1).
enum PhoneTab {
  /// Spaces, then channel or post list, then history.
  spaces('/'),

  /// The mentions of the person (01 D5).
  mentions('/mentions'),

  /// Running now (01 D10).
  running('/running'),

  /// The person: settings, devices and sessions, the emergency actions, logout.
  me('/settings');

  const PhoneTab(this.root);

  /// The path of the tab's first page.
  final String root;
}

/// The kind of one page of a tab's stack.
enum PhonePageKind {
  /// M1 Spaces.
  spaces,

  /// A channel: the post list of a forum (M2) or the main history of a text channel.
  channel,

  /// The history of a thread (M3).
  thread,

  /// The new chat view of a forum (01 6.8 item 8, M4-41) as a page of its own (brief M5-15
  /// Design note 2), also while a sent post waits for the server.
  newChat,

  /// Mentions.
  mentions,

  /// Running now: the control room M11.
  running,

  /// The run graph M12 of one run.
  runGraph,

  /// Live M10 (01 5.3; brief M6-16).
  live,

  /// Search.
  search,

  /// The Me page.
  me,

  /// One section of the settings.
  settingsSection,

  /// The emergency actions: the people (01 5.3 M13; R-PR-07).
  emergency,

  /// The emergency actions of one person.
  emergencyPerson,

  /// The built-in agents of an owner (01 6.20 item 6; brief A1-09).
  builtinAgents,

  /// M14 the overview of the area Cloud of an owner (28 21).
  cloud,

  /// One section of the area Cloud.
  cloudSection,

  /// One cloud session.
  cloudSession,

  /// The status page (16 12, M7-21).
  status,

  /// M9 Hosts and sessions (01 5.3; brief M5-12).
  hosts,

  /// M8 Terminal of one host with the extra keys bar (01 5.3; brief M5-12).
  terminal,

  /// "Not found or no access" (01 6.7).
  notFound,
}

/// One page of a tab's stack: its kind and the path that shows it on top.
final class PhonePage {
  /// Creates the page.
  const PhonePage(this.kind, this.path);

  /// What the page shows.
  final PhonePageKind kind;

  /// The router path whose stack has this page on top; going back to the page goes to it.
  final String path;

  @override
  bool operator ==(Object other) =>
      other is PhonePage && other.kind == kind && other.path == path;

  @override
  int get hashCode => Object.hash(kind, path);

  @override
  String toString() => 'PhonePage(${kind.name}, $path)';
}

/// The tab of [location] when [current] is the active tab.
///
/// The root path of a tab selects that tab. A thread stays in Mentions or Running when it was
/// opened there; [external] (a deep link or a push, 15 11) and every other thread, channel,
/// space or search path go to Spaces. The run graph of a control room card belongs to Running;
/// the run graph opened from the live box sheet of a thread (`from=thread`) stays in the tab of
/// that thread, on top of it (01 5.3 M3, M12). Settings, administration, Live (M10), the
/// status page (M7-21), the area Cloud (M14) and the hosts and their terminal (M9, M8) belong to Me. An unknown path
/// stays in [current].
///
/// Example: `tabOf(parseLocation(Uri.parse('/t/<id>')), PhoneTab.mentions)` is
/// [PhoneTab.mentions].
PhoneTab tabOf(
  AppLocation location,
  PhoneTab current, {
  bool external = false,
}) {
  switch (location) {
    case HomeLocation():
      return PhoneTab.spaces;
    case ViewLocation(view: AppView.mentions):
      return PhoneTab.mentions;
    case ViewLocation(view: AppView.running):
      return PhoneTab.running;
    case RunGraphLocation(fromThread: false):
      return PhoneTab.running;
    case RunGraphLocation(fromThread: true):
      if (external) return PhoneTab.spaces;
      return current == PhoneTab.mentions || current == PhoneTab.running
          ? current
          : PhoneTab.spaces;
    case SectionLocation() ||
        ViewLocation(view: AppView.live) ||
        CloudLocation() ||
        HostLocation():
      return PhoneTab.me;
    case ThreadLocation():
      if (external) return PhoneTab.spaces;
      return current == PhoneTab.mentions || current == PhoneTab.running
          ? current
          : PhoneTab.spaces;
    case SpaceLocation() ||
        ChannelLocation() ||
        NewChatLocation() ||
        ViewLocation():
      return PhoneTab.spaces;
    case UnknownLocation() || OnboardingLocation():
      return current;
  }
}

/// What a thread's stack needs to know about its channel: the channel, if stored, and its
/// main thread (a text channel), so the stack is spaces, channel, thread (brief M5-02 Design
/// note 2), and a main thread is not shown twice.
typedef ThreadChannel = ({ChannelId channel, ThreadId? mainThread});

/// The pages of [tab] for [location], bottom first; the last page is on top.
///
/// [channelOf] names the channel of a thread location once it is stored (null before: the
/// stack is spaces, thread, and the channel page joins when the thread arrives). A run graph
/// of a card lies on Running now; one opened from a thread lies on that thread's stack.
///
/// Example: in Spaces, `/t/<t>` of a forum `<c>` gives the pages Spaces (`/`), channel
/// (`/c/<c>`) and thread (`/t/<t>`); `/c/<c>/new` gives Spaces and the new chat view.
List<PhonePage> phoneStack(
  PhoneTab tab,
  Uri location, {
  ThreadChannel? channelOf,
}) {
  final path = location.toString();
  final parsed = parseLocation(location);
  final root = switch (tab) {
    PhoneTab.spaces => const PhonePage(PhonePageKind.spaces, '/'),
    PhoneTab.mentions => const PhonePage(PhonePageKind.mentions, '/mentions'),
    PhoneTab.running => const PhonePage(PhonePageKind.running, '/running'),
    PhoneTab.me => const PhonePage(PhonePageKind.me, '/settings'),
  };
  if (path == tab.root) return [root];
  switch (parsed) {
    case HomeLocation() || SpaceLocation():
      return [root];
    case ViewLocation(view: AppView.mentions || AppView.running):
      return [root];
    case ChannelLocation():
      return [root, PhonePage(PhonePageKind.channel, path)];
    // The new chat view of a forum lies on M1, where "+" and the draft row open it (brief
    // M5-15 Design note 2); back goes to M1. On the send the post's history replaces it.
    case NewChatLocation():
      return [root, PhonePage(PhonePageKind.newChat, path)];
    case ThreadLocation(:final threadId):
      return _threadStack(root, tab, threadId, path, channelOf);
    case RunGraphLocation(fromThread: false):
      return [root, PhonePage(PhonePageKind.runGraph, path)];
    case RunGraphLocation(fromThread: true, :final threadId):
      return [
        ..._threadStack(root, tab, threadId, '/t/${threadId.value}', channelOf),
        PhonePage(PhonePageKind.runGraph, path),
      ];
    case ViewLocation(view: AppView.search):
      return [root, PhonePage(PhonePageKind.search, path)];
    case ViewLocation(view: AppView.live):
      return [root, PhonePage(PhonePageKind.live, path)];
    // M14 under Me: the overview, a section on top of it, a session on top of its list.
    case CloudLocation(:final section, :final sessionId):
      return [
        root,
        const PhonePage(PhonePageKind.cloud, cloudPath),
        if (section != CloudSection.overview)
          PhonePage(PhonePageKind.cloudSection, CloudLocation(section).path),
        if (sessionId != null) PhonePage(PhonePageKind.cloudSession, path),
      ];
    // M9 under Me, and M8 of one host on top of it (brief M5-12).
    case HostLocation(hostId: null):
      return [root, PhonePage(PhonePageKind.hosts, path)];
    case HostLocation():
      return [
        root,
        const PhonePage(PhonePageKind.hosts, '/hosts'),
        PhonePage(PhonePageKind.terminal, path),
      ];
    case SectionLocation(area: SectionArea.settings, :final segments)
        when segments.length == 1:
      return [root, PhonePage(PhonePageKind.settingsSection, path)];
    case SectionLocation(area: SectionArea.settings, :final segments)
        when segments.isEmpty:
      return [root];
    // The status page under Me (M7-21).
    case SectionLocation(area: SectionArea.status):
      return [root, PhonePage(PhonePageKind.status, path)];
    // The emergency actions under Me (brief M5-09): the only administration on the phone.
    case SectionLocation(area: SectionArea.admin, segments: ['emergency']):
      return [root, PhonePage(PhonePageKind.emergency, path)];
    // The built-in agents under Me (brief A1-09): each agent in full on one page.
    case SectionLocation(area: SectionArea.admin, segments: ['agents']):
      return [root, PhonePage(PhonePageKind.builtinAgents, path)];
    case SectionLocation(area: SectionArea.admin, segments: ['emergency', _]):
      return [
        root,
        const PhonePage(PhonePageKind.emergency, '/admin/emergency'),
        PhonePage(PhonePageKind.emergencyPerson, path),
      ];
    default:
      return [root, PhonePage(PhonePageKind.notFound, path)];
  }
}

List<PhonePage> _threadStack(
  PhonePage root,
  PhoneTab tab,
  ThreadId threadId,
  String path,
  ThreadChannel? channel,
) => [
  root,
  if (tab == PhoneTab.spaces &&
      channel != null &&
      channel.mainThread != threadId)
    PhonePage(PhonePageKind.channel, '/c/${channel.channel.value}'),
  PhonePage(PhonePageKind.thread, path),
];
