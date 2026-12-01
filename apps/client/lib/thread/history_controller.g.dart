// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'history_controller.dart';

// **************************************************************************
// RiverpodGenerator
// **************************************************************************

// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, type=warning
/// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).

@ProviderFor(HistoryController)
final historyControllerProvider = HistoryControllerFamily._();

/// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).
final class HistoryControllerProvider
    extends $NotifierProvider<HistoryController, HistoryViewState> {
  /// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).
  HistoryControllerProvider._({
    required HistoryControllerFamily super.from,
    required String super.argument,
  }) : super(
         retry: null,
         name: r'historyControllerProvider',
         isAutoDispose: true,
         dependencies: null,
         $allTransitiveDependencies: null,
       );

  @override
  String debugGetCreateSourceHash() => _$historyControllerHash();

  @override
  String toString() {
    return r'historyControllerProvider'
        ''
        '($argument)';
  }

  @$internal
  @override
  HistoryController create() => HistoryController();

  /// {@macro riverpod.override_with_value}
  Override overrideWithValue(HistoryViewState value) {
    return $ProviderOverride(
      origin: this,
      providerOverride: $SyncValueProvider<HistoryViewState>(value),
    );
  }

  @override
  bool operator ==(Object other) {
    return other is HistoryControllerProvider && other.argument == argument;
  }

  @override
  int get hashCode {
    return argument.hashCode;
  }
}

String _$historyControllerHash() => r'5c6d5788a9f795b403ac522f4529e4f94458740e';

/// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).

final class HistoryControllerFamily extends $Family
    with
        $ClassFamilyOverride<
          HistoryController,
          HistoryViewState,
          HistoryViewState,
          HistoryViewState,
          String
        > {
  HistoryControllerFamily._()
    : super(
        retry: null,
        name: r'historyControllerProvider',
        dependencies: null,
        $allTransitiveDependencies: null,
        isAutoDispose: true,
      );

  /// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).

  HistoryControllerProvider call(String threadId) =>
      HistoryControllerProvider._(argument: threadId, from: this);

  @override
  String toString() => r'historyControllerProvider';
}

/// The controller of the history of [threadId] while a column shows it (`autoDispose`, 15 4).

abstract class _$HistoryController extends $Notifier<HistoryViewState> {
  late final _$args = ref.$arg as String;
  String get threadId => _$args;

  HistoryViewState build(String threadId);
  @$mustCallSuper
  @override
  WhenComplete runBuild() {
    final ref = this.ref as $Ref<HistoryViewState, HistoryViewState>;
    final element =
        ref.element
            as $ClassProviderElement<
              AnyNotifier<HistoryViewState, HistoryViewState>,
              HistoryViewState,
              Object?,
              Object?
            >;
    return element.handleCreate(ref, () => build(_$args));
  }
}
