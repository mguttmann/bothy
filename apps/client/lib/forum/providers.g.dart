// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'providers.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// The server side of the project banner over the signed-in session (F-PROJEKT-BEREIT), null
/// without a session; tests override it.

@ProviderFor(projectReadinessPort)
final projectReadinessPortProvider = ProjectReadinessPortProvider._();

/// The server side of the project banner over the signed-in session (F-PROJEKT-BEREIT), null
/// without a session; tests override it.

final class ProjectReadinessPortProvider
    extends
        $FunctionalProvider<
          ProjectReadinessPort?,
          ProjectReadinessPort?,
          ProjectReadinessPort?
        >
    with $Provider<ProjectReadinessPort?> {
  /// The server side of the project banner over the signed-in session (F-PROJEKT-BEREIT), null
  /// without a session; tests override it.
  ProjectReadinessPortProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'projectReadinessPortProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$projectReadinessPortHash();

  @$internal
  @override
  $ProviderElement<ProjectReadinessPort?> $createElement(
    $ProviderPointer pointer,
  ) => $ProviderElement(pointer);

  @override
  ProjectReadinessPort? create(Ref ref) {
    return projectReadinessPort(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(ProjectReadinessPort? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<ProjectReadinessPort?>(value),
    );
  }
}

String _$projectReadinessPortHash() =>
    r'20ef7fa3f966be1ede03d11cbbbad952681513e8';

/// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
/// while a banner of the forum is shown, so the banner over the post list and the banner of each
/// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
/// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
/// the provider's error, shown by the banner, and is not repeated by Riverpod
/// ([_noRetry]). The banner asks only for a person with `manage`.

@ProviderFor(projectReadiness)
final projectReadinessProvider = ProjectReadinessFamily._();

/// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
/// while a banner of the forum is shown, so the banner over the post list and the banner of each
/// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
/// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
/// the provider's error, shown by the banner, and is not repeated by Riverpod
/// ([_noRetry]). The banner asks only for a person with `manage`.

final class ProjectReadinessProvider
    extends
        $FunctionalProvider<
          AsyncValue<ProjectReadinessView?>,
          ProjectReadinessView?,
          FutureOr<ProjectReadinessView?>
        >
    with
        $FutureModifier<ProjectReadinessView?>,
        $FutureProvider<ProjectReadinessView?> {
  /// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
  /// while a banner of the forum is shown, so the banner over the post list and the banner of each
  /// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
  /// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
  /// the provider's error, shown by the banner, and is not repeated by Riverpod
  /// ([_noRetry]). The banner asks only for a person with `manage`.
  ProjectReadinessProvider._({
    required ProjectReadinessFamily super.from,
    required String super.argument,
  }) : super(
         retry: _noRetry,
         name: r'projectReadinessProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$projectReadinessHash();

  @override
  String toString() {
    return r'projectReadinessProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $FutureProviderElement<ProjectReadinessView?> $createElement(
    $ProviderPointer pointer,
  ) => $FutureProviderElement(pointer);

  @override
  FutureOr<ProjectReadinessView?> create(Ref ref) {
    final argument = this.argument as String;
    return projectReadiness(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is ProjectReadinessProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$projectReadinessHash() => r'51dec9a40a4e0c5ddf576bc1d0dce59d59f9e5fa';

/// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
/// while a banner of the forum is shown, so the banner over the post list and the banner of each
/// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
/// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
/// the provider's error, shown by the banner, and is not repeated by Riverpod
/// ([_noRetry]). The banner asks only for a person with `manage`.

final class ProjectReadinessFamily extends $Family
    with $FunctionalFamilyOverride<FutureOr<ProjectReadinessView?>, String> {
  ProjectReadinessFamily._()
    : super(
        retry: _noRetry,
        name: r'projectReadinessProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The readiness of the project forum [forumId] for its banners (F-PROJEKT-BEREIT): read once
  /// while a banner of the forum is shown, so the banner over the post list and the banner of each
  /// chat share one read and a chat switch inside the forum asks nothing. "Check again" and an
  /// owner action read again (`ref.invalidate`); leaving the forum ends the cache. A failed read is
  /// the provider's error, shown by the banner, and is not repeated by Riverpod
  /// ([_noRetry]). The banner asks only for a person with `manage`.

  ProjectReadinessProvider call(String forumId) =>
      ProjectReadinessProvider._(argument: forumId, from: this);

  @override
  String toString() => r'projectReadinessProvider';
}

/// The channel [channelId] on every change, null while it is not stored; a channel that is
/// stored later (opened by a link before the sync brought it) shows when it arrives.

@ProviderFor(storedChannel)
final storedChannelProvider = StoredChannelFamily._();

/// The channel [channelId] on every change, null while it is not stored; a channel that is
/// stored later (opened by a link before the sync brought it) shows when it arrives.

final class StoredChannelProvider
    extends
        $FunctionalProvider<AsyncValue<Channel?>, Channel?, Stream<Channel?>>
    with $FutureModifier<Channel?>, $StreamProvider<Channel?> {
  /// The channel [channelId] on every change, null while it is not stored; a channel that is
  /// stored later (opened by a link before the sync brought it) shows when it arrives.
  StoredChannelProvider._({
    required StoredChannelFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'storedChannelProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$storedChannelHash();

  @override
  String toString() {
    return r'storedChannelProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<Channel?> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<Channel?> create(Ref ref) {
    final argument = this.argument as String;
    return storedChannel(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is StoredChannelProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$storedChannelHash() => r'0d75c7bbc59c7aa9eaa3b968fd1ae7d3894fcb21';

/// The channel [channelId] on every change, null while it is not stored; a channel that is
/// stored later (opened by a link before the sync brought it) shows when it arrives.

final class StoredChannelFamily extends $Family
    with $FunctionalFamilyOverride<Stream<Channel?>, String> {
  StoredChannelFamily._()
    : super(
        retry: null,
        name: r'storedChannelProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The channel [channelId] on every change, null while it is not stored; a channel that is
  /// stored later (opened by a link before the sync brought it) shows when it arrives.

  StoredChannelProvider call(String channelId) =>
      StoredChannelProvider._(argument: channelId, from: this);

  @override
  String toString() => r'storedChannelProvider';
}

/// Every stored thread by channel, latest activity first within a channel (finding #1152):
/// the one database stream behind [forumThreadsProvider] of every channel, so a stored message
/// costs the same reads whatever the number of channels (`ThreadsDao.watchByChannel`).

@ProviderFor(storedThreadsByChannel)
final storedThreadsByChannelProvider = StoredThreadsByChannelProvider._();

/// Every stored thread by channel, latest activity first within a channel (finding #1152):
/// the one database stream behind [forumThreadsProvider] of every channel, so a stored message
/// costs the same reads whatever the number of channels (`ThreadsDao.watchByChannel`).

final class StoredThreadsByChannelProvider
    extends
        $FunctionalProvider<
          AsyncValue<Map<ChannelId, List<Thread>>>,
          Map<ChannelId, List<Thread>>,
          Stream<Map<ChannelId, List<Thread>>>
        >
    with
        $FutureModifier<Map<ChannelId, List<Thread>>>,
        $StreamProvider<Map<ChannelId, List<Thread>>> {
  /// Every stored thread by channel, latest activity first within a channel (finding #1152):
  /// the one database stream behind [forumThreadsProvider] of every channel, so a stored message
  /// costs the same reads whatever the number of channels (`ThreadsDao.watchByChannel`).
  StoredThreadsByChannelProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'storedThreadsByChannelProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$storedThreadsByChannelHash();

  @$internal
  @override
  $StreamProviderElement<Map<ChannelId, List<Thread>>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<Map<ChannelId, List<Thread>>> create(Ref ref) {
    return storedThreadsByChannel(ref);
  }
}

String _$storedThreadsByChannelHash() =>
    r'e80ed53e38a6ee37cd08f3c2d4d2ac8e1ee6ff15';

/// The stored threads of [channelId], latest activity first; empty while they load. Selected
/// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
/// because the stream keeps the list of an unchanged channel.

@ProviderFor(forumThreads)
final forumThreadsProvider = ForumThreadsFamily._();

/// The stored threads of [channelId], latest activity first; empty while they load. Selected
/// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
/// because the stream keeps the list of an unchanged channel.

final class ForumThreadsProvider
    extends $FunctionalProvider<List<Thread>, List<Thread>, List<Thread>>
    with $Provider<List<Thread>> {
  /// The stored threads of [channelId], latest activity first; empty while they load. Selected
  /// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
  /// because the stream keeps the list of an unchanged channel.
  ForumThreadsProvider._({
    required ForumThreadsFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'forumThreadsProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$forumThreadsHash();

  @override
  String toString() {
    return r'forumThreadsProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $ProviderElement<List<Thread>> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  List<Thread> create(Ref ref) {
    final argument = this.argument as String;
    return forumThreads(ref, argument);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(List<Thread> value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<List<Thread>>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is ForumThreadsProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$forumThreadsHash() => r'80c1c3c803fbcd905edd35adad057d24393232d6';

/// The stored threads of [channelId], latest activity first; empty while they load. Selected
/// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
/// because the stream keeps the list of an unchanged channel.

final class ForumThreadsFamily extends $Family
    with $FunctionalFamilyOverride<List<Thread>, String> {
  ForumThreadsFamily._()
    : super(
        retry: null,
        name: r'forumThreadsProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The stored threads of [channelId], latest activity first; empty while they load. Selected
  /// from [storedThreadsByChannelProvider]: it changes only when the threads of this channel do,
  /// because the stream keeps the list of an unchanged channel.

  ForumThreadsProvider call(String channelId) =>
      ForumThreadsProvider._(argument: channelId, from: this);

  @override
  String toString() => r'forumThreadsProvider';
}

/// The tags of the forum [channelId] in their order.

@ProviderFor(forumTags)
final forumTagsProvider = ForumTagsFamily._();

/// The tags of the forum [channelId] in their order.

final class ForumTagsProvider
    extends
        $FunctionalProvider<
          AsyncValue<List<ForumTag>>,
          List<ForumTag>,
          Stream<List<ForumTag>>
        >
    with $FutureModifier<List<ForumTag>>, $StreamProvider<List<ForumTag>> {
  /// The tags of the forum [channelId] in their order.
  ForumTagsProvider._({
    required ForumTagsFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'forumTagsProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$forumTagsHash();

  @override
  String toString() {
    return r'forumTagsProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<List<ForumTag>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<List<ForumTag>> create(Ref ref) {
    final argument = this.argument as String;
    return forumTags(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is ForumTagsProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$forumTagsHash() => r'a711b3014943930ed77a86a598ac3980d0a97e15';

/// The tags of the forum [channelId] in their order.

final class ForumTagsFamily extends $Family
    with $FunctionalFamilyOverride<Stream<List<ForumTag>>, String> {
  ForumTagsFamily._()
    : super(
        retry: null,
        name: r'forumTagsProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The tags of the forum [channelId] in their order.

  ForumTagsProvider call(String channelId) =>
      ForumTagsProvider._(argument: channelId, from: this);

  @override
  String toString() => r'forumTagsProvider';
}

/// Every stored run by channel in queue order (finding #1152): the one database stream behind
/// [channelRunsProvider] of every channel (`RunsDao.watchByChannel`).

@ProviderFor(storedRunsByChannel)
final storedRunsByChannelProvider = StoredRunsByChannelProvider._();

/// Every stored run by channel in queue order (finding #1152): the one database stream behind
/// [channelRunsProvider] of every channel (`RunsDao.watchByChannel`).

final class StoredRunsByChannelProvider
    extends
        $FunctionalProvider<
          AsyncValue<Map<ChannelId, List<RunSummary>>>,
          Map<ChannelId, List<RunSummary>>,
          Stream<Map<ChannelId, List<RunSummary>>>
        >
    with
        $FutureModifier<Map<ChannelId, List<RunSummary>>>,
        $StreamProvider<Map<ChannelId, List<RunSummary>>> {
  /// Every stored run by channel in queue order (finding #1152): the one database stream behind
  /// [channelRunsProvider] of every channel (`RunsDao.watchByChannel`).
  StoredRunsByChannelProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'storedRunsByChannelProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$storedRunsByChannelHash();

  @$internal
  @override
  $StreamProviderElement<Map<ChannelId, List<RunSummary>>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<Map<ChannelId, List<RunSummary>>> create(Ref ref) {
    return storedRunsByChannel(ref);
  }
}

String _$storedRunsByChannelHash() =>
    r'19b67da1c4a108c8aff36972515f9a0563391cc9';

/// The stored runs of [channelId] in queue order; empty while they load. Selected from
/// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.

@ProviderFor(channelRuns)
final channelRunsProvider = ChannelRunsFamily._();

/// The stored runs of [channelId] in queue order; empty while they load. Selected from
/// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.

final class ChannelRunsProvider
    extends
        $FunctionalProvider<
          List<RunSummary>,
          List<RunSummary>,
          List<RunSummary>
        >
    with $Provider<List<RunSummary>> {
  /// The stored runs of [channelId] in queue order; empty while they load. Selected from
  /// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.
  ChannelRunsProvider._({
    required ChannelRunsFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'channelRunsProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$channelRunsHash();

  @override
  String toString() {
    return r'channelRunsProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $ProviderElement<List<RunSummary>> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  List<RunSummary> create(Ref ref) {
    final argument = this.argument as String;
    return channelRuns(ref, argument);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(List<RunSummary> value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<List<RunSummary>>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is ChannelRunsProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$channelRunsHash() => r'72f592b3b2189e9bdf8f9bfecc4424261e0bc2ce';

/// The stored runs of [channelId] in queue order; empty while they load. Selected from
/// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.

final class ChannelRunsFamily extends $Family
    with $FunctionalFamilyOverride<List<RunSummary>, String> {
  ChannelRunsFamily._()
    : super(
        retry: null,
        name: r'channelRunsProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The stored runs of [channelId] in queue order; empty while they load. Selected from
  /// [storedRunsByChannelProvider], so it changes only when the runs of this channel do.

  ChannelRunsProvider call(String channelId) =>
      ChannelRunsProvider._(argument: channelId, from: this);

  @override
  String toString() => r'channelRunsProvider';
}

/// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
/// default; docs/DECISIONS.md D-M4-19-4).

@ProviderFor(doneCollapsed)
final doneCollapsedProvider = DoneCollapsedFamily._();

/// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
/// default; docs/DECISIONS.md D-M4-19-4).

final class DoneCollapsedProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, Stream<bool>>
    with $FutureModifier<bool>, $StreamProvider<bool> {
  /// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
  /// default; docs/DECISIONS.md D-M4-19-4).
  DoneCollapsedProvider._({
    required DoneCollapsedFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'doneCollapsedProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$doneCollapsedHash();

  @override
  String toString() {
    return r'doneCollapsedProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<bool> create(Ref ref) {
    final argument = this.argument as String;
    return doneCollapsed(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is DoneCollapsedProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$doneCollapsedHash() => r'2b02a3dde4d142ecbb6bdc28a9607f2adeb367d7';

/// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
/// default; docs/DECISIONS.md D-M4-19-4).

final class DoneCollapsedFamily extends $Family
    with $FunctionalFamilyOverride<Stream<bool>, String> {
  DoneCollapsedFamily._()
    : super(
        retry: null,
        name: r'doneCollapsedProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// Whether the Done section of [channelId] is collapsed on this device (01 6.1; collapsed by
  /// default; docs/DECISIONS.md D-M4-19-4).

  DoneCollapsedProvider call(String channelId) =>
      DoneCollapsedProvider._(argument: channelId, from: this);

  @override
  String toString() => r'doneCollapsedProvider';
}

/// Whether the forum overview is pinned as its own column on this device (01 D15, 6.8 item 7;
/// kept in the local view state, never synchronized, D-SB-6). False until stored.

@ProviderFor(overviewPinned)
final overviewPinnedProvider = OverviewPinnedProvider._();

/// Whether the forum overview is pinned as its own column on this device (01 D15, 6.8 item 7;
/// kept in the local view state, never synchronized, D-SB-6). False until stored.

final class OverviewPinnedProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, Stream<bool>>
    with $FutureModifier<bool>, $StreamProvider<bool> {
  /// Whether the forum overview is pinned as its own column on this device (01 D15, 6.8 item 7;
  /// kept in the local view state, never synchronized, D-SB-6). False until stored.
  OverviewPinnedProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'overviewPinnedProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$overviewPinnedHash();

  @$internal
  @override
  $StreamProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<bool> create(Ref ref) {
    return overviewPinned(ref);
  }
}

String _$overviewPinnedHash() => r'307bd82dc92691c6e5ed00e8feccba092aa98bbf';

/// Whether the channel column next to an open thread is hidden on this device (01 D1, D2;
/// M4-42): the main history of a text channel or the pinned overview of a forum. Kept in the
/// local view state, never synchronized, like the pin (D-SB-6). False until stored.

@ProviderFor(channelColumnHidden)
final channelColumnHiddenProvider = ChannelColumnHiddenProvider._();

/// Whether the channel column next to an open thread is hidden on this device (01 D1, D2;
/// M4-42): the main history of a text channel or the pinned overview of a forum. Kept in the
/// local view state, never synchronized, like the pin (D-SB-6). False until stored.

final class ChannelColumnHiddenProvider
    extends $FunctionalProvider<AsyncValue<bool>, bool, Stream<bool>>
    with $FutureModifier<bool>, $StreamProvider<bool> {
  /// Whether the channel column next to an open thread is hidden on this device (01 D1, D2;
  /// M4-42): the main history of a text channel or the pinned overview of a forum. Kept in the
  /// local view state, never synchronized, like the pin (D-SB-6). False until stored.
  ChannelColumnHiddenProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'channelColumnHiddenProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$channelColumnHiddenHash();

  @$internal
  @override
  $StreamProviderElement<bool> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<bool> create(Ref ref) {
    return channelColumnHidden(ref);
  }
}

String _$channelColumnHiddenHash() =>
    r'c4131676e940051827f1dad72ff0c89b4f34b6e8';

/// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
/// 01 6.8 item 8, brief M4-41), or null.

@ProviderFor(channelDraft)
final channelDraftProvider = ChannelDraftFamily._();

/// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
/// 01 6.8 item 8, brief M4-41), or null.

final class ChannelDraftProvider
    extends $FunctionalProvider<AsyncValue<Draft?>, Draft?, Stream<Draft?>>
    with $FutureModifier<Draft?>, $StreamProvider<Draft?> {
  /// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
  /// 01 6.8 item 8, brief M4-41), or null.
  ChannelDraftProvider._({
    required ChannelDraftFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'channelDraftProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$channelDraftHash();

  @override
  String toString() {
    return r'channelDraftProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<Draft?> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<Draft?> create(Ref ref) {
    final argument = this.argument as String;
    return channelDraft(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is ChannelDraftProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$channelDraftHash() => r'0d37d6d1ebe13a2763ae9d30b5f90f2ac0d2bea9';

/// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
/// 01 6.8 item 8, brief M4-41), or null.

final class ChannelDraftFamily extends $Family
    with $FunctionalFamilyOverride<Stream<Draft?>, String> {
  ChannelDraftFamily._()
    : super(
        retry: null,
        name: r'channelDraftProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The person's stored draft of a new post in [channelId] (03 `drafts` with `thread_id` NULL;
  /// 01 6.8 item 8, brief M4-41), or null.

  ChannelDraftProvider call(String channelId) =>
      ChannelDraftProvider._(argument: channelId, from: this);

  @override
  String toString() => r'channelDraftProvider';
}

/// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
/// Threads from a message (`parent_message_id`) are not posts of the forum's list.

@ProviderFor(pendingPosts)
final pendingPostsProvider = PendingPostsFamily._();

/// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
/// Threads from a message (`parent_message_id`) are not posts of the forum's list.

final class PendingPostsProvider
    extends
        $FunctionalProvider<
          AsyncValue<List<PendingPost>>,
          List<PendingPost>,
          Stream<List<PendingPost>>
        >
    with
        $FutureModifier<List<PendingPost>>,
        $StreamProvider<List<PendingPost>> {
  /// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
  /// Threads from a message (`parent_message_id`) are not posts of the forum's list.
  PendingPostsProvider._({
    required PendingPostsFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'pendingPostsProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$pendingPostsHash();

  @override
  String toString() {
    return r'pendingPostsProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<List<PendingPost>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<List<PendingPost>> create(Ref ref) {
    final argument = this.argument as String;
    return pendingPosts(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is PendingPostsProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$pendingPostsHash() => r'f8458e9cdede22b8b27bb5895cb73bc461dae773';

/// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
/// Threads from a message (`parent_message_id`) are not posts of the forum's list.

final class PendingPostsFamily extends $Family
    with $FunctionalFamilyOverride<Stream<List<PendingPost>>, String> {
  PendingPostsFamily._()
    : super(
        retry: null,
        name: r'pendingPostsProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The new posts of the forum [channelId] that wait in the outbox or were refused, newest first.
  /// Threads from a message (`parent_message_id`) are not posts of the forum's list.

  PendingPostsProvider call(String channelId) =>
      PendingPostsProvider._(argument: channelId, from: this);

  @override
  String toString() => r'pendingPostsProvider';
}

/// The text of the newest draft write of the person's draft of a new post in [channelId] that
/// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
/// than the stored draft, so the draft row and the new chat view use it, also after a restart
/// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
/// gives null then.

@ProviderFor(unsentChannelDraft)
final unsentChannelDraftProvider = UnsentChannelDraftFamily._();

/// The text of the newest draft write of the person's draft of a new post in [channelId] that
/// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
/// than the stored draft, so the draft row and the new chat view use it, also after a restart
/// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
/// gives null then.

final class UnsentChannelDraftProvider
    extends $FunctionalProvider<AsyncValue<String?>, String?, Stream<String?>>
    with $FutureModifier<String?>, $StreamProvider<String?> {
  /// The text of the newest draft write of the person's draft of a new post in [channelId] that
  /// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
  /// than the stored draft, so the draft row and the new chat view use it, also after a restart
  /// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
  /// gives null then.
  UnsentChannelDraftProvider._({
    required UnsentChannelDraftFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'unsentChannelDraftProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$unsentChannelDraftHash();

  @override
  String toString() {
    return r'unsentChannelDraftProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<String?> $createElement($ProviderPointer pointer) =>
      $StreamProviderElement(pointer);

  @override
  Stream<String?> create(Ref ref) {
    final argument = this.argument as String;
    return unsentChannelDraft(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is UnsentChannelDraftProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$unsentChannelDraftHash() =>
    r'5ce43cdf6148fbb51c95c1f55c5fcf916ba59abd';

/// The text of the newest draft write of the person's draft of a new post in [channelId] that
/// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
/// than the stored draft, so the draft row and the new chat view use it, also after a restart
/// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
/// gives null then.

final class UnsentChannelDraftFamily extends $Family
    with $FunctionalFamilyOverride<Stream<String?>, String> {
  UnsentChannelDraftFamily._()
    : super(
        retry: null,
        name: r'unsentChannelDraftProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The text of the newest draft write of the person's draft of a new post in [channelId] that
  /// this device has not had confirmed yet, or null when none waits (04 13; brief M4-41): newer
  /// than the stored draft, so the draft row and the new chat view use it, also after a restart
  /// while offline. A new post queued after that write ends the draft (`clear_draft`), so it
  /// gives null then.

  UnsentChannelDraftProvider call(String channelId) =>
      UnsentChannelDraftProvider._(argument: channelId, from: this);

  @override
  String toString() => r'unsentChannelDraftProvider';
}

/// A title and tags the new chat view of a forum starts with (brief M4-41): "Edit" of a refused
/// post hands them over, because the server's draft has neither (D-M4-41-2). The view takes
/// them once ([take]).

@ProviderFor(NewChatPreset)
final newChatPresetProvider = NewChatPresetProvider._();

/// A title and tags the new chat view of a forum starts with (brief M4-41): "Edit" of a refused
/// post hands them over, because the server's draft has neither (D-M4-41-2). The view takes
/// them once ([take]).
final class NewChatPresetProvider
    extends
        $NotifierProvider<
          NewChatPreset,
          Map<ChannelId, (String, List<ForumTagId>)>
        > {
  /// A title and tags the new chat view of a forum starts with (brief M4-41): "Edit" of a refused
  /// post hands them over, because the server's draft has neither (D-M4-41-2). The view takes
  /// them once ([take]).
  NewChatPresetProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'newChatPresetProvider',
        isAutoDispose: false,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$newChatPresetHash();

  @$internal
  @override
  NewChatPreset create() => NewChatPreset();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(Map<ChannelId, (String, List<ForumTagId>)> value) {
    return $ProviderOverride(
      origin: this,
      providerOverride:
          $SyncValueProvider<Map<ChannelId, (String, List<ForumTagId>)>>(value),
    );
  }
}

String _$newChatPresetHash() => r'e812885311b0ba9d154cda00c66eb3158a71fde3';

/// A title and tags the new chat view of a forum starts with (brief M4-41): "Edit" of a refused
/// post hands them over, because the server's draft has neither (D-M4-41-2). The view takes
/// them once ([take]).

abstract class _$NewChatPreset
    extends $Notifier<Map<ChannelId, (String, List<ForumTagId>)>> {
  Map<ChannelId, (String, List<ForumTagId>)> build();
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref =
        this.ref
            as $Ref<
              Map<ChannelId, (String, List<ForumTagId>)>,
              Map<ChannelId, (String, List<ForumTagId>)>
            >;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<
                Map<ChannelId, (String, List<ForumTagId>)>,
                Map<ChannelId, (String, List<ForumTagId>)>
              >,
              Map<ChannelId, (String, List<ForumTagId>)>,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, build);
  }
}

/// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
/// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
/// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
/// otherwise read "Sending" for ever.

@ProviderFor(failedPosts)
final failedPostsProvider = FailedPostsFamily._();

/// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
/// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
/// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
/// otherwise read "Sending" for ever.

final class FailedPostsProvider
    extends
        $FunctionalProvider<
          AsyncValue<List<FailedPost>>,
          List<FailedPost>,
          Stream<List<FailedPost>>
        >
    with $FutureModifier<List<FailedPost>>, $StreamProvider<List<FailedPost>> {
  /// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
  /// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
  /// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
  /// otherwise read "Sending" for ever.
  FailedPostsProvider._({
    required FailedPostsFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'failedPostsProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$failedPostsHash();

  @override
  String toString() {
    return r'failedPostsProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  $StreamProviderElement<List<FailedPost>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<List<FailedPost>> create(Ref ref) {
    final argument = this.argument as String;
    return failedPosts(ref, argument);
  }

  @override
  bool operator ==(Object other) {
    return other is FailedPostsProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$failedPostsHash() => r'66b2829633a1a18704be7dd394339861f817f382';

/// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
/// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
/// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
/// otherwise read "Sending" for ever.

final class FailedPostsFamily extends $Family
    with $FunctionalFamilyOverride<Stream<List<FailedPost>>, String> {
  FailedPostsFamily._()
    : super(
        retry: null,
        name: r'failedPostsProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The new posts of [channelId] that cannot go without the person, oldest first (04 13.2 item
  /// 5): those the server refused (`createThread` entries of the outbox in `failed`) and those
  /// that wait for an upload that failed for good (FEAT-NEW-CHAT-ATTACH, FNCA/4), which would
  /// otherwise read "Sending" for ever.

  FailedPostsProvider call(String channelId) =>
      FailedPostsProvider._(argument: channelId, from: this);

  @override
  String toString() => r'failedPostsProvider';
}

/// The display names of the stored principals (the operator agent of a row).

@ProviderFor(principalNames)
final principalNamesProvider = PrincipalNamesProvider._();

/// The display names of the stored principals (the operator agent of a row).

final class PrincipalNamesProvider
    extends
        $FunctionalProvider<
          AsyncValue<Map<PrincipalId, String>>,
          Map<PrincipalId, String>,
          Stream<Map<PrincipalId, String>>
        >
    with
        $FutureModifier<Map<PrincipalId, String>>,
        $StreamProvider<Map<PrincipalId, String>> {
  /// The display names of the stored principals (the operator agent of a row).
  PrincipalNamesProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'principalNamesProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$principalNamesHash();

  @$internal
  @override
  $StreamProviderElement<Map<PrincipalId, String>> $createElement(
    $ProviderPointer pointer,
  ) => $StreamProviderElement(pointer);

  @override
  Stream<Map<PrincipalId, String>> create(Ref ref) {
    return principalNames(ref);
  }
}

String _$principalNamesHash() => r'35603b8dc17b473c929ddeb9b3904d1cefef4908';

/// The filters of the post list of [channelId]; they last while the app runs.

@ProviderFor(PostListFilterOf)
final postListFilterOfProvider = PostListFilterOfFamily._();

/// The filters of the post list of [channelId]; they last while the app runs.
final class PostListFilterOfProvider
    extends $NotifierProvider<PostListFilterOf, PostListFilter> {
  /// The filters of the post list of [channelId]; they last while the app runs.
  PostListFilterOfProvider._({
    required PostListFilterOfFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'postListFilterOfProvider',
         isAutoDispose: false,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$postListFilterOfHash();

  @override
  String toString() {
    return r'postListFilterOfProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  PostListFilterOf create() => PostListFilterOf();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(PostListFilter value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<PostListFilter>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is PostListFilterOfProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$postListFilterOfHash() => r'18549c39a0e9ff197927b200ddf8942f8f227bc4';

/// The filters of the post list of [channelId]; they last while the app runs.

final class PostListFilterOfFamily extends $Family
    with
        $ClassFamilyOverride<
          PostListFilterOf,
          PostListFilter,
          PostListFilter,
          PostListFilter,
          String
        > {
  PostListFilterOfFamily._()
    : super(
        retry: null,
        name: r'postListFilterOfProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: false,
      );

  /// The filters of the post list of [channelId]; they last while the app runs.

  PostListFilterOfProvider call(String channelId) =>
      PostListFilterOfProvider._(argument: channelId, from: this);

  @override
  String toString() => r'postListFilterOfProvider';
}

/// The filters of the post list of [channelId]; they last while the app runs.

abstract class _$PostListFilterOf extends $Notifier<PostListFilter> {
  late final _$args = ref.$arg as String;
  String get channelId => _$args;

  PostListFilter build(String channelId);
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<PostListFilter, PostListFilter>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<PostListFilter, PostListFilter>,
              PostListFilter,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, () => build(_$args));
  }
}

/// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
/// not stored.

@ProviderFor(postList)
final postListProvider = PostListFamily._();

/// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
/// not stored.

final class PostListProvider
    extends $FunctionalProvider<PostListModel?, PostListModel?, PostListModel?>
    with $Provider<PostListModel?> {
  /// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
  /// not stored.
  PostListProvider._({
    required PostListFamily super.from,
    required (String, PostListFilter) super.argument,
  }) : super(
         retry: null,
         name: r'postListProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$postListHash();

  @override
  String toString() {
    return r'postListProvider'
        ''
        '$argument';
  }

  @$internal
  @override
  $ProviderElement<PostListModel?> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  PostListModel? create(Ref ref) {
    final argument = this.argument as (String, PostListFilter);
    return postList(ref, argument.$1, argument.$2);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(PostListModel? value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<PostListModel?>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is PostListProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$postListHash() => r'f576f9470e413a6ffaba20af8cb210ef2540475f';

/// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
/// not stored.

final class PostListFamily extends $Family
    with $FunctionalFamilyOverride<PostListModel?, (String, PostListFilter)> {
  PostListFamily._()
    : super(
        retry: null,
        name: r'postListProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The post list of [channelId] with [filter] (`buildPostList`); null while the channel is
  /// not stored.

  PostListProvider call(String channelId, PostListFilter filter) =>
      PostListProvider._(argument: (channelId, filter), from: this);

  @override
  String toString() => r'postListProvider';
}

/// The scroll offset of the post list of [channelId] where the person left it; it lasts while
/// the app runs, so opening a post (another route, a new column) keeps the place.

@ProviderFor(PostListOffset)
final postListOffsetProvider = PostListOffsetFamily._();

/// The scroll offset of the post list of [channelId] where the person left it; it lasts while
/// the app runs, so opening a post (another route, a new column) keeps the place.
final class PostListOffsetProvider
    extends $NotifierProvider<PostListOffset, double> {
  /// The scroll offset of the post list of [channelId] where the person left it; it lasts while
  /// the app runs, so opening a post (another route, a new column) keeps the place.
  PostListOffsetProvider._({
    required PostListOffsetFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'postListOffsetProvider',
         isAutoDispose: false,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$postListOffsetHash();

  @override
  String toString() {
    return r'postListOffsetProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  PostListOffset create() => PostListOffset();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(double value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<double>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is PostListOffsetProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$postListOffsetHash() => r'51de882ffee678df7e41d1c1238e1c114312e214';

/// The scroll offset of the post list of [channelId] where the person left it; it lasts while
/// the app runs, so opening a post (another route, a new column) keeps the place.

final class PostListOffsetFamily extends $Family
    with $ClassFamilyOverride<PostListOffset, double, double, double, String> {
  PostListOffsetFamily._()
    : super(
        retry: null,
        name: r'postListOffsetProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: false,
      );

  /// The scroll offset of the post list of [channelId] where the person left it; it lasts while
  /// the app runs, so opening a post (another route, a new column) keeps the place.

  PostListOffsetProvider call(String channelId) =>
      PostListOffsetProvider._(argument: channelId, from: this);

  @override
  String toString() => r'postListOffsetProvider';
}

/// The scroll offset of the post list of [channelId] where the person left it; it lasts while
/// the app runs, so opening a post (another route, a new column) keeps the place.

abstract class _$PostListOffset extends $Notifier<double> {
  late final _$args = ref.$arg as String;
  String get channelId => _$args;

  double build(String channelId);
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<double, double>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<double, double>,
              double,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, () => build(_$args));
  }
}

/// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
/// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
/// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
/// because the new database holds none of the loaded pages (D-M4-19-16).

@ProviderFor(ForumPager)
final forumPagerProvider = ForumPagerFamily._();

/// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
/// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
/// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
/// because the new database holds none of the loaded pages (D-M4-19-16).
final class ForumPagerProvider
    extends $NotifierProvider<ForumPager, PagerState> {
  /// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
  /// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
  /// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
  /// because the new database holds none of the loaded pages (D-M4-19-16).
  ForumPagerProvider._({
    required ForumPagerFamily super.from,
    required (String, String) super.argument,
  }) : super(
         retry: null,
         name: r'forumPagerProvider',
         isAutoDispose: false,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$forumPagerHash();

  @override
  String toString() {
    return r'forumPagerProvider'
        ''
        '$argument';
  }

  @$internal
  @override
  ForumPager create() => ForumPager();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(PagerState value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<PagerState>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is ForumPagerProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$forumPagerHash() => r'1a461fead8f43303d4dc12fbfe1a80362d3a0ce2';

/// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
/// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
/// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
/// because the new database holds none of the loaded pages (D-M4-19-16).

final class ForumPagerFamily extends $Family
    with
        $ClassFamilyOverride<
          ForumPager,
          PagerState,
          PagerState,
          PagerState,
          (String, String)
        > {
  ForumPagerFamily._()
    : super(
        retry: null,
        name: r'forumPagerProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: false,
      );

  /// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
  /// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
  /// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
  /// because the new database holds none of the loaded pages (D-M4-19-16).

  ForumPagerProvider call(String channelId, String sort) =>
      ForumPagerProvider._(argument: (channelId, sort), from: this);

  @override
  String toString() => r'forumPagerProvider';
}

/// The paging of the post list of [channelId] in the order [sort] (a `ForumSort` code):
/// pages of `listChannelThreads` go into `threads` (brief M4-19 Design note 3;
/// docs/DECISIONS.md D-M4-19-5). A new engine (a logout, a new login) starts the paging again,
/// because the new database holds none of the loaded pages (D-M4-19-16).

abstract class _$ForumPager extends $Notifier<PagerState> {
  late final _$args = ref.$arg as (String, String);
  String get channelId => _$args.$1;
  String get sort => _$args.$2;

  PagerState build(String channelId, String sort);
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<PagerState, PagerState>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<PagerState, PagerState>,
              PagerState,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, () => build(_$args.$1, _$args.$2));
  }
}

/// The threads this run's new posts created (brief M4-41), or an empty registry without a
/// session.

@ProviderFor(createdPosts)
final createdPostsProvider = CreatedPostsProvider._();

/// The threads this run's new posts created (brief M4-41), or an empty registry without a
/// session.

final class CreatedPostsProvider
    extends $FunctionalProvider<CreatedPosts, CreatedPosts, CreatedPosts>
    with $Provider<CreatedPosts> {
  /// The threads this run's new posts created (brief M4-41), or an empty registry without a
  /// session.
  CreatedPostsProvider._()
    : super(
        from: null,
        argument: null,
        retry: null,
        name: r'createdPostsProvider',
        isAutoDispose: true,
        dependencies: null,
        $allTransitiveDependencies: null,
      );

  @override
  String debugGetCreateSourceHash() => _$createdPostsHash();

  @$internal
  @override
  $ProviderElement<CreatedPosts> $createElement($ProviderPointer pointer) =>
      $ProviderElement(pointer);

  @override
  CreatedPosts create(Ref ref) {
    return createdPosts(ref);
  }

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(CreatedPosts value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<CreatedPosts>(value),
    );
  }
}

String _$createdPostsHash() => r'ebbc508c25e007f4af20d801806a45d585cf4750';
