// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'database.dart';

// ignore_for_file: type=lint
class SearchIndex extends Table
    with
        TableInfo<SearchIndex, SearchIndexData>,
        VirtualTableInfo<SearchIndex, SearchIndexData> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  SearchIndex(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  static const VerificationMeta _targetIdMeta = const VerificationMeta(
    'targetId',
  );
  late final GeneratedColumn<String> targetId = GeneratedColumn<String>(
    'target_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  static const VerificationMeta _spaceIdMeta = const VerificationMeta(
    'spaceId',
  );
  late final GeneratedColumn<String> spaceId = GeneratedColumn<String>(
    'space_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  static const VerificationMeta _bodyMeta = const VerificationMeta('body');
  late final GeneratedColumn<String> body = GeneratedColumn<String>(
    'body',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
    $customConstraints: '',
  );
  @override
  List<GeneratedColumn> get $columns => [
    kind,
    targetId,
    threadId,
    channelId,
    spaceId,
    body,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'search_index';
  @override
  VerificationContext validateIntegrity(
    Insertable<SearchIndexData> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('target_id')) {
      context.handle(
        _targetIdMeta,
        targetId.isAcceptableOrUnknown(data['target_id']!, _targetIdMeta),
      );
    } else if (isInserting) {
      context.missing(_targetIdMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('space_id')) {
      context.handle(
        _spaceIdMeta,
        spaceId.isAcceptableOrUnknown(data['space_id']!, _spaceIdMeta),
      );
    } else if (isInserting) {
      context.missing(_spaceIdMeta);
    }
    if (data.containsKey('body')) {
      context.handle(
        _bodyMeta,
        body.isAcceptableOrUnknown(data['body']!, _bodyMeta),
      );
    } else if (isInserting) {
      context.missing(_bodyMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => const {};
  @override
  SearchIndexData map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SearchIndexData(
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      targetId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      spaceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}space_id'],
      )!,
      body: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}body'],
      )!,
    );
  }

  @override
  SearchIndex createAlias(String alias) {
    return SearchIndex(attachedDatabase, alias);
  }

  @override
  bool get dontWriteConstraints => true;
  @override
  String get moduleAndArgs =>
      'fts5(kind UNINDEXED, target_id UNINDEXED, thread_id UNINDEXED, channel_id UNINDEXED, space_id UNINDEXED, body, tokenize = \'unicode61 remove_diacritics 2\')';
}

class SearchIndexData extends DataClass implements Insertable<SearchIndexData> {
  final String kind;
  final String targetId;
  final String threadId;
  final String channelId;
  final String spaceId;
  final String body;
  const SearchIndexData({
    required this.kind,
    required this.targetId,
    required this.threadId,
    required this.channelId,
    required this.spaceId,
    required this.body,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['kind'] = Variable<String>(kind);
    map['target_id'] = Variable<String>(targetId);
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    map['space_id'] = Variable<String>(spaceId);
    map['body'] = Variable<String>(body);
    return map;
  }

  SearchIndexCompanion toCompanion(bool nullToAbsent) {
    return SearchIndexCompanion(
      kind: Value(kind),
      targetId: Value(targetId),
      threadId: Value(threadId),
      channelId: Value(channelId),
      spaceId: Value(spaceId),
      body: Value(body),
    );
  }

  factory SearchIndexData.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SearchIndexData(
      kind: serializer.fromJson<String>(json['kind']),
      targetId: serializer.fromJson<String>(json['target_id']),
      threadId: serializer.fromJson<String>(json['thread_id']),
      channelId: serializer.fromJson<String>(json['channel_id']),
      spaceId: serializer.fromJson<String>(json['space_id']),
      body: serializer.fromJson<String>(json['body']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'kind': serializer.toJson<String>(kind),
      'target_id': serializer.toJson<String>(targetId),
      'thread_id': serializer.toJson<String>(threadId),
      'channel_id': serializer.toJson<String>(channelId),
      'space_id': serializer.toJson<String>(spaceId),
      'body': serializer.toJson<String>(body),
    };
  }

  SearchIndexData copyWith({
    String? kind,
    String? targetId,
    String? threadId,
    String? channelId,
    String? spaceId,
    String? body,
  }) => SearchIndexData(
    kind: kind ?? this.kind,
    targetId: targetId ?? this.targetId,
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
    spaceId: spaceId ?? this.spaceId,
    body: body ?? this.body,
  );
  SearchIndexData copyWithCompanion(SearchIndexCompanion data) {
    return SearchIndexData(
      kind: data.kind.present ? data.kind.value : this.kind,
      targetId: data.targetId.present ? data.targetId.value : this.targetId,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      spaceId: data.spaceId.present ? data.spaceId.value : this.spaceId,
      body: data.body.present ? data.body.value : this.body,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SearchIndexData(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('spaceId: $spaceId, ')
          ..write('body: $body')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(kind, targetId, threadId, channelId, spaceId, body);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SearchIndexData &&
          other.kind == this.kind &&
          other.targetId == this.targetId &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.spaceId == this.spaceId &&
          other.body == this.body);
}

class SearchIndexCompanion extends UpdateCompanion<SearchIndexData> {
  final Value<String> kind;
  final Value<String> targetId;
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<String> spaceId;
  final Value<String> body;
  final Value<int> rowid;
  const SearchIndexCompanion({
    this.kind = const Value.absent(),
    this.targetId = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.spaceId = const Value.absent(),
    this.body = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  SearchIndexCompanion.insert({
    required String kind,
    required String targetId,
    required String threadId,
    required String channelId,
    required String spaceId,
    required String body,
    this.rowid = const Value.absent(),
  }) : kind = Value(kind),
       targetId = Value(targetId),
       threadId = Value(threadId),
       channelId = Value(channelId),
       spaceId = Value(spaceId),
       body = Value(body);
  static Insertable<SearchIndexData> custom({
    Expression<String>? kind,
    Expression<String>? targetId,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<String>? spaceId,
    Expression<String>? body,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (kind != null) 'kind': kind,
      if (targetId != null) 'target_id': targetId,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (spaceId != null) 'space_id': spaceId,
      if (body != null) 'body': body,
      if (rowid != null) 'rowid': rowid,
    });
  }

  SearchIndexCompanion copyWith({
    Value<String>? kind,
    Value<String>? targetId,
    Value<String>? threadId,
    Value<String>? channelId,
    Value<String>? spaceId,
    Value<String>? body,
    Value<int>? rowid,
  }) {
    return SearchIndexCompanion(
      kind: kind ?? this.kind,
      targetId: targetId ?? this.targetId,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      spaceId: spaceId ?? this.spaceId,
      body: body ?? this.body,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (targetId.present) {
      map['target_id'] = Variable<String>(targetId.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (spaceId.present) {
      map['space_id'] = Variable<String>(spaceId.value);
    }
    if (body.present) {
      map['body'] = Variable<String>(body.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SearchIndexCompanion(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('spaceId: $spaceId, ')
          ..write('body: $body, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $SpacesTable extends Spaces with TableInfo<$SpacesTable, SpaceRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $SpacesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _iconMeta = const VerificationMeta('icon');
  @override
  late final GeneratedColumn<String> icon = GeneratedColumn<String>(
    'icon',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _colorMeta = const VerificationMeta('color');
  @override
  late final GeneratedColumn<String> color = GeneratedColumn<String>(
    'color',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _sortKeyMeta = const VerificationMeta(
    'sortKey',
  );
  @override
  late final GeneratedColumn<String> sortKey = GeneratedColumn<String>(
    'sort_key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _defaultOperatorAgentIdMeta =
      const VerificationMeta('defaultOperatorAgentId');
  @override
  late final GeneratedColumn<String> defaultOperatorAgentId =
      GeneratedColumn<String>(
        'default_operator_agent_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _archivedAtMeta = const VerificationMeta(
    'archivedAt',
  );
  @override
  late final GeneratedColumn<DateTime> archivedAt = GeneratedColumn<DateTime>(
    'archived_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _levelMeta = const VerificationMeta('level');
  @override
  late final GeneratedColumn<String> level = GeneratedColumn<String>(
    'level',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _capabilitiesMeta = const VerificationMeta(
    'capabilities',
  );
  @override
  late final GeneratedColumn<String> capabilities = GeneratedColumn<String>(
    'capabilities',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('[]'),
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    name,
    icon,
    color,
    sortKey,
    defaultOperatorAgentId,
    createdAt,
    archivedAt,
    version,
    level,
    capabilities,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'spaces';
  @override
  VerificationContext validateIntegrity(
    Insertable<SpaceRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('name')) {
      context.handle(
        _nameMeta,
        name.isAcceptableOrUnknown(data['name']!, _nameMeta),
      );
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('icon')) {
      context.handle(
        _iconMeta,
        icon.isAcceptableOrUnknown(data['icon']!, _iconMeta),
      );
    }
    if (data.containsKey('color')) {
      context.handle(
        _colorMeta,
        color.isAcceptableOrUnknown(data['color']!, _colorMeta),
      );
    }
    if (data.containsKey('sort_key')) {
      context.handle(
        _sortKeyMeta,
        sortKey.isAcceptableOrUnknown(data['sort_key']!, _sortKeyMeta),
      );
    } else if (isInserting) {
      context.missing(_sortKeyMeta);
    }
    if (data.containsKey('default_operator_agent_id')) {
      context.handle(
        _defaultOperatorAgentIdMeta,
        defaultOperatorAgentId.isAcceptableOrUnknown(
          data['default_operator_agent_id']!,
          _defaultOperatorAgentIdMeta,
        ),
      );
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('archived_at')) {
      context.handle(
        _archivedAtMeta,
        archivedAt.isAcceptableOrUnknown(data['archived_at']!, _archivedAtMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('level')) {
      context.handle(
        _levelMeta,
        level.isAcceptableOrUnknown(data['level']!, _levelMeta),
      );
    }
    if (data.containsKey('capabilities')) {
      context.handle(
        _capabilitiesMeta,
        capabilities.isAcceptableOrUnknown(
          data['capabilities']!,
          _capabilitiesMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  SpaceRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SpaceRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      name: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}name'],
      )!,
      icon: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}icon'],
      ),
      color: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}color'],
      ),
      sortKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sort_key'],
      )!,
      defaultOperatorAgentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}default_operator_agent_id'],
      ),
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      archivedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}archived_at'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      level: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}level'],
      ),
      capabilities: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}capabilities'],
      )!,
    );
  }

  @override
  $SpacesTable createAlias(String alias) {
    return $SpacesTable(attachedDatabase, alias);
  }
}

class SpaceRow extends DataClass implements Insertable<SpaceRow> {
  /// 03 `spaces.id`.
  final String id;

  /// 03 `spaces.name`.
  final String name;

  /// 03 `spaces.icon`.
  final String? icon;

  /// 03 `spaces.color`.
  final String? color;

  /// 03 `spaces.sort_key`.
  final String sortKey;

  /// 03 `spaces.default_operator_agent_id`.
  final String? defaultOperatorAgentId;

  /// 03 `spaces.created_at`.
  final DateTime createdAt;

  /// 03 `spaces.archived_at`.
  final DateTime? archivedAt;

  /// 03 `spaces.version`.
  final int version;

  /// API `SpaceView.level`; null until a snapshot or `getSpace` delivered it (15 1 principle 1).
  final String? level;

  /// API `SpaceView.capabilities` as a JSON array of codes.
  final String capabilities;
  const SpaceRow({
    required this.id,
    required this.name,
    this.icon,
    this.color,
    required this.sortKey,
    this.defaultOperatorAgentId,
    required this.createdAt,
    this.archivedAt,
    required this.version,
    this.level,
    required this.capabilities,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['name'] = Variable<String>(name);
    if (!nullToAbsent || icon != null) {
      map['icon'] = Variable<String>(icon);
    }
    if (!nullToAbsent || color != null) {
      map['color'] = Variable<String>(color);
    }
    map['sort_key'] = Variable<String>(sortKey);
    if (!nullToAbsent || defaultOperatorAgentId != null) {
      map['default_operator_agent_id'] = Variable<String>(
        defaultOperatorAgentId,
      );
    }
    map['created_at'] = Variable<DateTime>(createdAt);
    if (!nullToAbsent || archivedAt != null) {
      map['archived_at'] = Variable<DateTime>(archivedAt);
    }
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || level != null) {
      map['level'] = Variable<String>(level);
    }
    map['capabilities'] = Variable<String>(capabilities);
    return map;
  }

  SpacesCompanion toCompanion(bool nullToAbsent) {
    return SpacesCompanion(
      id: Value(id),
      name: Value(name),
      icon: icon == null && nullToAbsent ? const Value.absent() : Value(icon),
      color: color == null && nullToAbsent
          ? const Value.absent()
          : Value(color),
      sortKey: Value(sortKey),
      defaultOperatorAgentId: defaultOperatorAgentId == null && nullToAbsent
          ? const Value.absent()
          : Value(defaultOperatorAgentId),
      createdAt: Value(createdAt),
      archivedAt: archivedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(archivedAt),
      version: Value(version),
      level: level == null && nullToAbsent
          ? const Value.absent()
          : Value(level),
      capabilities: Value(capabilities),
    );
  }

  factory SpaceRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SpaceRow(
      id: serializer.fromJson<String>(json['id']),
      name: serializer.fromJson<String>(json['name']),
      icon: serializer.fromJson<String?>(json['icon']),
      color: serializer.fromJson<String?>(json['color']),
      sortKey: serializer.fromJson<String>(json['sortKey']),
      defaultOperatorAgentId: serializer.fromJson<String?>(
        json['defaultOperatorAgentId'],
      ),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      archivedAt: serializer.fromJson<DateTime?>(json['archivedAt']),
      version: serializer.fromJson<int>(json['version']),
      level: serializer.fromJson<String?>(json['level']),
      capabilities: serializer.fromJson<String>(json['capabilities']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'name': serializer.toJson<String>(name),
      'icon': serializer.toJson<String?>(icon),
      'color': serializer.toJson<String?>(color),
      'sortKey': serializer.toJson<String>(sortKey),
      'defaultOperatorAgentId': serializer.toJson<String?>(
        defaultOperatorAgentId,
      ),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'archivedAt': serializer.toJson<DateTime?>(archivedAt),
      'version': serializer.toJson<int>(version),
      'level': serializer.toJson<String?>(level),
      'capabilities': serializer.toJson<String>(capabilities),
    };
  }

  SpaceRow copyWith({
    String? id,
    String? name,
    Value<String?> icon = const Value.absent(),
    Value<String?> color = const Value.absent(),
    String? sortKey,
    Value<String?> defaultOperatorAgentId = const Value.absent(),
    DateTime? createdAt,
    Value<DateTime?> archivedAt = const Value.absent(),
    int? version,
    Value<String?> level = const Value.absent(),
    String? capabilities,
  }) => SpaceRow(
    id: id ?? this.id,
    name: name ?? this.name,
    icon: icon.present ? icon.value : this.icon,
    color: color.present ? color.value : this.color,
    sortKey: sortKey ?? this.sortKey,
    defaultOperatorAgentId: defaultOperatorAgentId.present
        ? defaultOperatorAgentId.value
        : this.defaultOperatorAgentId,
    createdAt: createdAt ?? this.createdAt,
    archivedAt: archivedAt.present ? archivedAt.value : this.archivedAt,
    version: version ?? this.version,
    level: level.present ? level.value : this.level,
    capabilities: capabilities ?? this.capabilities,
  );
  SpaceRow copyWithCompanion(SpacesCompanion data) {
    return SpaceRow(
      id: data.id.present ? data.id.value : this.id,
      name: data.name.present ? data.name.value : this.name,
      icon: data.icon.present ? data.icon.value : this.icon,
      color: data.color.present ? data.color.value : this.color,
      sortKey: data.sortKey.present ? data.sortKey.value : this.sortKey,
      defaultOperatorAgentId: data.defaultOperatorAgentId.present
          ? data.defaultOperatorAgentId.value
          : this.defaultOperatorAgentId,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      archivedAt: data.archivedAt.present
          ? data.archivedAt.value
          : this.archivedAt,
      version: data.version.present ? data.version.value : this.version,
      level: data.level.present ? data.level.value : this.level,
      capabilities: data.capabilities.present
          ? data.capabilities.value
          : this.capabilities,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SpaceRow(')
          ..write('id: $id, ')
          ..write('name: $name, ')
          ..write('icon: $icon, ')
          ..write('color: $color, ')
          ..write('sortKey: $sortKey, ')
          ..write('defaultOperatorAgentId: $defaultOperatorAgentId, ')
          ..write('createdAt: $createdAt, ')
          ..write('archivedAt: $archivedAt, ')
          ..write('version: $version, ')
          ..write('level: $level, ')
          ..write('capabilities: $capabilities')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    name,
    icon,
    color,
    sortKey,
    defaultOperatorAgentId,
    createdAt,
    archivedAt,
    version,
    level,
    capabilities,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SpaceRow &&
          other.id == this.id &&
          other.name == this.name &&
          other.icon == this.icon &&
          other.color == this.color &&
          other.sortKey == this.sortKey &&
          other.defaultOperatorAgentId == this.defaultOperatorAgentId &&
          other.createdAt == this.createdAt &&
          other.archivedAt == this.archivedAt &&
          other.version == this.version &&
          other.level == this.level &&
          other.capabilities == this.capabilities);
}

class SpacesCompanion extends UpdateCompanion<SpaceRow> {
  final Value<String> id;
  final Value<String> name;
  final Value<String?> icon;
  final Value<String?> color;
  final Value<String> sortKey;
  final Value<String?> defaultOperatorAgentId;
  final Value<DateTime> createdAt;
  final Value<DateTime?> archivedAt;
  final Value<int> version;
  final Value<String?> level;
  final Value<String> capabilities;
  final Value<int> rowid;
  const SpacesCompanion({
    this.id = const Value.absent(),
    this.name = const Value.absent(),
    this.icon = const Value.absent(),
    this.color = const Value.absent(),
    this.sortKey = const Value.absent(),
    this.defaultOperatorAgentId = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.archivedAt = const Value.absent(),
    this.version = const Value.absent(),
    this.level = const Value.absent(),
    this.capabilities = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  SpacesCompanion.insert({
    required String id,
    required String name,
    this.icon = const Value.absent(),
    this.color = const Value.absent(),
    required String sortKey,
    this.defaultOperatorAgentId = const Value.absent(),
    required DateTime createdAt,
    this.archivedAt = const Value.absent(),
    required int version,
    this.level = const Value.absent(),
    this.capabilities = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       name = Value(name),
       sortKey = Value(sortKey),
       createdAt = Value(createdAt),
       version = Value(version);
  static Insertable<SpaceRow> custom({
    Expression<String>? id,
    Expression<String>? name,
    Expression<String>? icon,
    Expression<String>? color,
    Expression<String>? sortKey,
    Expression<String>? defaultOperatorAgentId,
    Expression<DateTime>? createdAt,
    Expression<DateTime>? archivedAt,
    Expression<int>? version,
    Expression<String>? level,
    Expression<String>? capabilities,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (name != null) 'name': name,
      if (icon != null) 'icon': icon,
      if (color != null) 'color': color,
      if (sortKey != null) 'sort_key': sortKey,
      if (defaultOperatorAgentId != null)
        'default_operator_agent_id': defaultOperatorAgentId,
      if (createdAt != null) 'created_at': createdAt,
      if (archivedAt != null) 'archived_at': archivedAt,
      if (version != null) 'version': version,
      if (level != null) 'level': level,
      if (capabilities != null) 'capabilities': capabilities,
      if (rowid != null) 'rowid': rowid,
    });
  }

  SpacesCompanion copyWith({
    Value<String>? id,
    Value<String>? name,
    Value<String?>? icon,
    Value<String?>? color,
    Value<String>? sortKey,
    Value<String?>? defaultOperatorAgentId,
    Value<DateTime>? createdAt,
    Value<DateTime?>? archivedAt,
    Value<int>? version,
    Value<String?>? level,
    Value<String>? capabilities,
    Value<int>? rowid,
  }) {
    return SpacesCompanion(
      id: id ?? this.id,
      name: name ?? this.name,
      icon: icon ?? this.icon,
      color: color ?? this.color,
      sortKey: sortKey ?? this.sortKey,
      defaultOperatorAgentId:
          defaultOperatorAgentId ?? this.defaultOperatorAgentId,
      createdAt: createdAt ?? this.createdAt,
      archivedAt: archivedAt ?? this.archivedAt,
      version: version ?? this.version,
      level: level ?? this.level,
      capabilities: capabilities ?? this.capabilities,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (icon.present) {
      map['icon'] = Variable<String>(icon.value);
    }
    if (color.present) {
      map['color'] = Variable<String>(color.value);
    }
    if (sortKey.present) {
      map['sort_key'] = Variable<String>(sortKey.value);
    }
    if (defaultOperatorAgentId.present) {
      map['default_operator_agent_id'] = Variable<String>(
        defaultOperatorAgentId.value,
      );
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (archivedAt.present) {
      map['archived_at'] = Variable<DateTime>(archivedAt.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (level.present) {
      map['level'] = Variable<String>(level.value);
    }
    if (capabilities.present) {
      map['capabilities'] = Variable<String>(capabilities.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SpacesCompanion(')
          ..write('id: $id, ')
          ..write('name: $name, ')
          ..write('icon: $icon, ')
          ..write('color: $color, ')
          ..write('sortKey: $sortKey, ')
          ..write('defaultOperatorAgentId: $defaultOperatorAgentId, ')
          ..write('createdAt: $createdAt, ')
          ..write('archivedAt: $archivedAt, ')
          ..write('version: $version, ')
          ..write('level: $level, ')
          ..write('capabilities: $capabilities, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $UserSpaceStatesTable extends UserSpaceStates
    with TableInfo<$UserSpaceStatesTable, UserSpaceStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $UserSpaceStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _spaceIdMeta = const VerificationMeta(
    'spaceId',
  );
  @override
  late final GeneratedColumn<String> spaceId = GeneratedColumn<String>(
    'space_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _collapsedMeta = const VerificationMeta(
    'collapsed',
  );
  @override
  late final GeneratedColumn<bool> collapsed = GeneratedColumn<bool>(
    'collapsed',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("collapsed" IN (0, 1))',
    ),
  );
  static const VerificationMeta _sortKeyMeta = const VerificationMeta(
    'sortKey',
  );
  @override
  late final GeneratedColumn<String> sortKey = GeneratedColumn<String>(
    'sort_key',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedByDeviceIdMeta = const VerificationMeta(
    'updatedByDeviceId',
  );
  @override
  late final GeneratedColumn<String> updatedByDeviceId =
      GeneratedColumn<String>(
        'updated_by_device_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _channelOrderMeta = const VerificationMeta(
    'channelOrder',
  );
  @override
  late final GeneratedColumn<String> channelOrder = GeneratedColumn<String>(
    'channel_order',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    spaceId,
    collapsed,
    sortKey,
    version,
    updatedByDeviceId,
    channelOrder,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'user_space_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<UserSpaceStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('space_id')) {
      context.handle(
        _spaceIdMeta,
        spaceId.isAcceptableOrUnknown(data['space_id']!, _spaceIdMeta),
      );
    } else if (isInserting) {
      context.missing(_spaceIdMeta);
    }
    if (data.containsKey('collapsed')) {
      context.handle(
        _collapsedMeta,
        collapsed.isAcceptableOrUnknown(data['collapsed']!, _collapsedMeta),
      );
    } else if (isInserting) {
      context.missing(_collapsedMeta);
    }
    if (data.containsKey('sort_key')) {
      context.handle(
        _sortKeyMeta,
        sortKey.isAcceptableOrUnknown(data['sort_key']!, _sortKeyMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('updated_by_device_id')) {
      context.handle(
        _updatedByDeviceIdMeta,
        updatedByDeviceId.isAcceptableOrUnknown(
          data['updated_by_device_id']!,
          _updatedByDeviceIdMeta,
        ),
      );
    }
    if (data.containsKey('channel_order')) {
      context.handle(
        _channelOrderMeta,
        channelOrder.isAcceptableOrUnknown(
          data['channel_order']!,
          _channelOrderMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {spaceId};
  @override
  UserSpaceStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return UserSpaceStateRow(
      spaceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}space_id'],
      )!,
      collapsed: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}collapsed'],
      )!,
      sortKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sort_key'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      updatedByDeviceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}updated_by_device_id'],
      ),
      channelOrder: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_order'],
      ),
    );
  }

  @override
  $UserSpaceStatesTable createAlias(String alias) {
    return $UserSpaceStatesTable(attachedDatabase, alias);
  }
}

class UserSpaceStateRow extends DataClass
    implements Insertable<UserSpaceStateRow> {
  /// 03 `user_space_states.space_id`.
  final String spaceId;

  /// 03 `user_space_states.collapsed`.
  final bool collapsed;

  /// 03 `user_space_states.sort_key`.
  final String? sortKey;

  /// 03 `user_space_states.version`.
  final int version;

  /// 03 `user_space_states.updated_by_device_id`.
  final String? updatedByDeviceId;

  /// 03 `user_space_states.channel_order` as a JSON array of channel IDs; null is the default
  /// order (version 12, M4-51).
  final String? channelOrder;
  const UserSpaceStateRow({
    required this.spaceId,
    required this.collapsed,
    this.sortKey,
    required this.version,
    this.updatedByDeviceId,
    this.channelOrder,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['space_id'] = Variable<String>(spaceId);
    map['collapsed'] = Variable<bool>(collapsed);
    if (!nullToAbsent || sortKey != null) {
      map['sort_key'] = Variable<String>(sortKey);
    }
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || updatedByDeviceId != null) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId);
    }
    if (!nullToAbsent || channelOrder != null) {
      map['channel_order'] = Variable<String>(channelOrder);
    }
    return map;
  }

  UserSpaceStatesCompanion toCompanion(bool nullToAbsent) {
    return UserSpaceStatesCompanion(
      spaceId: Value(spaceId),
      collapsed: Value(collapsed),
      sortKey: sortKey == null && nullToAbsent
          ? const Value.absent()
          : Value(sortKey),
      version: Value(version),
      updatedByDeviceId: updatedByDeviceId == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedByDeviceId),
      channelOrder: channelOrder == null && nullToAbsent
          ? const Value.absent()
          : Value(channelOrder),
    );
  }

  factory UserSpaceStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return UserSpaceStateRow(
      spaceId: serializer.fromJson<String>(json['spaceId']),
      collapsed: serializer.fromJson<bool>(json['collapsed']),
      sortKey: serializer.fromJson<String?>(json['sortKey']),
      version: serializer.fromJson<int>(json['version']),
      updatedByDeviceId: serializer.fromJson<String?>(
        json['updatedByDeviceId'],
      ),
      channelOrder: serializer.fromJson<String?>(json['channelOrder']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'spaceId': serializer.toJson<String>(spaceId),
      'collapsed': serializer.toJson<bool>(collapsed),
      'sortKey': serializer.toJson<String?>(sortKey),
      'version': serializer.toJson<int>(version),
      'updatedByDeviceId': serializer.toJson<String?>(updatedByDeviceId),
      'channelOrder': serializer.toJson<String?>(channelOrder),
    };
  }

  UserSpaceStateRow copyWith({
    String? spaceId,
    bool? collapsed,
    Value<String?> sortKey = const Value.absent(),
    int? version,
    Value<String?> updatedByDeviceId = const Value.absent(),
    Value<String?> channelOrder = const Value.absent(),
  }) => UserSpaceStateRow(
    spaceId: spaceId ?? this.spaceId,
    collapsed: collapsed ?? this.collapsed,
    sortKey: sortKey.present ? sortKey.value : this.sortKey,
    version: version ?? this.version,
    updatedByDeviceId: updatedByDeviceId.present
        ? updatedByDeviceId.value
        : this.updatedByDeviceId,
    channelOrder: channelOrder.present ? channelOrder.value : this.channelOrder,
  );
  UserSpaceStateRow copyWithCompanion(UserSpaceStatesCompanion data) {
    return UserSpaceStateRow(
      spaceId: data.spaceId.present ? data.spaceId.value : this.spaceId,
      collapsed: data.collapsed.present ? data.collapsed.value : this.collapsed,
      sortKey: data.sortKey.present ? data.sortKey.value : this.sortKey,
      version: data.version.present ? data.version.value : this.version,
      updatedByDeviceId: data.updatedByDeviceId.present
          ? data.updatedByDeviceId.value
          : this.updatedByDeviceId,
      channelOrder: data.channelOrder.present
          ? data.channelOrder.value
          : this.channelOrder,
    );
  }

  @override
  String toString() {
    return (StringBuffer('UserSpaceStateRow(')
          ..write('spaceId: $spaceId, ')
          ..write('collapsed: $collapsed, ')
          ..write('sortKey: $sortKey, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('channelOrder: $channelOrder')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    spaceId,
    collapsed,
    sortKey,
    version,
    updatedByDeviceId,
    channelOrder,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is UserSpaceStateRow &&
          other.spaceId == this.spaceId &&
          other.collapsed == this.collapsed &&
          other.sortKey == this.sortKey &&
          other.version == this.version &&
          other.updatedByDeviceId == this.updatedByDeviceId &&
          other.channelOrder == this.channelOrder);
}

class UserSpaceStatesCompanion extends UpdateCompanion<UserSpaceStateRow> {
  final Value<String> spaceId;
  final Value<bool> collapsed;
  final Value<String?> sortKey;
  final Value<int> version;
  final Value<String?> updatedByDeviceId;
  final Value<String?> channelOrder;
  final Value<int> rowid;
  const UserSpaceStatesCompanion({
    this.spaceId = const Value.absent(),
    this.collapsed = const Value.absent(),
    this.sortKey = const Value.absent(),
    this.version = const Value.absent(),
    this.updatedByDeviceId = const Value.absent(),
    this.channelOrder = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  UserSpaceStatesCompanion.insert({
    required String spaceId,
    required bool collapsed,
    this.sortKey = const Value.absent(),
    required int version,
    this.updatedByDeviceId = const Value.absent(),
    this.channelOrder = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : spaceId = Value(spaceId),
       collapsed = Value(collapsed),
       version = Value(version);
  static Insertable<UserSpaceStateRow> custom({
    Expression<String>? spaceId,
    Expression<bool>? collapsed,
    Expression<String>? sortKey,
    Expression<int>? version,
    Expression<String>? updatedByDeviceId,
    Expression<String>? channelOrder,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (spaceId != null) 'space_id': spaceId,
      if (collapsed != null) 'collapsed': collapsed,
      if (sortKey != null) 'sort_key': sortKey,
      if (version != null) 'version': version,
      if (updatedByDeviceId != null) 'updated_by_device_id': updatedByDeviceId,
      if (channelOrder != null) 'channel_order': channelOrder,
      if (rowid != null) 'rowid': rowid,
    });
  }

  UserSpaceStatesCompanion copyWith({
    Value<String>? spaceId,
    Value<bool>? collapsed,
    Value<String?>? sortKey,
    Value<int>? version,
    Value<String?>? updatedByDeviceId,
    Value<String?>? channelOrder,
    Value<int>? rowid,
  }) {
    return UserSpaceStatesCompanion(
      spaceId: spaceId ?? this.spaceId,
      collapsed: collapsed ?? this.collapsed,
      sortKey: sortKey ?? this.sortKey,
      version: version ?? this.version,
      updatedByDeviceId: updatedByDeviceId ?? this.updatedByDeviceId,
      channelOrder: channelOrder ?? this.channelOrder,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (spaceId.present) {
      map['space_id'] = Variable<String>(spaceId.value);
    }
    if (collapsed.present) {
      map['collapsed'] = Variable<bool>(collapsed.value);
    }
    if (sortKey.present) {
      map['sort_key'] = Variable<String>(sortKey.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (updatedByDeviceId.present) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId.value);
    }
    if (channelOrder.present) {
      map['channel_order'] = Variable<String>(channelOrder.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('UserSpaceStatesCompanion(')
          ..write('spaceId: $spaceId, ')
          ..write('collapsed: $collapsed, ')
          ..write('sortKey: $sortKey, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('channelOrder: $channelOrder, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $UserChannelStatesTable extends UserChannelStates
    with TableInfo<$UserChannelStatesTable, UserChannelStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $UserChannelStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadOrderMeta = const VerificationMeta(
    'threadOrder',
  );
  @override
  late final GeneratedColumn<String> threadOrder = GeneratedColumn<String>(
    'thread_order',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('[]'),
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedByDeviceIdMeta = const VerificationMeta(
    'updatedByDeviceId',
  );
  @override
  late final GeneratedColumn<String> updatedByDeviceId =
      GeneratedColumn<String>(
        'updated_by_device_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _hiddenAtMeta = const VerificationMeta(
    'hiddenAt',
  );
  @override
  late final GeneratedColumn<DateTime> hiddenAt = GeneratedColumn<DateTime>(
    'hidden_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _pinnedAtMeta = const VerificationMeta(
    'pinnedAt',
  );
  @override
  late final GeneratedColumn<DateTime> pinnedAt = GeneratedColumn<DateTime>(
    'pinned_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _pinnedThreadsMeta = const VerificationMeta(
    'pinnedThreads',
  );
  @override
  late final GeneratedColumn<String> pinnedThreads = GeneratedColumn<String>(
    'pinned_threads',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('[]'),
  );
  @override
  List<GeneratedColumn> get $columns => [
    channelId,
    threadOrder,
    version,
    updatedByDeviceId,
    hiddenAt,
    pinnedAt,
    pinnedThreads,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'user_channel_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<UserChannelStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('thread_order')) {
      context.handle(
        _threadOrderMeta,
        threadOrder.isAcceptableOrUnknown(
          data['thread_order']!,
          _threadOrderMeta,
        ),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('updated_by_device_id')) {
      context.handle(
        _updatedByDeviceIdMeta,
        updatedByDeviceId.isAcceptableOrUnknown(
          data['updated_by_device_id']!,
          _updatedByDeviceIdMeta,
        ),
      );
    }
    if (data.containsKey('hidden_at')) {
      context.handle(
        _hiddenAtMeta,
        hiddenAt.isAcceptableOrUnknown(data['hidden_at']!, _hiddenAtMeta),
      );
    }
    if (data.containsKey('pinned_at')) {
      context.handle(
        _pinnedAtMeta,
        pinnedAt.isAcceptableOrUnknown(data['pinned_at']!, _pinnedAtMeta),
      );
    }
    if (data.containsKey('pinned_threads')) {
      context.handle(
        _pinnedThreadsMeta,
        pinnedThreads.isAcceptableOrUnknown(
          data['pinned_threads']!,
          _pinnedThreadsMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {channelId};
  @override
  UserChannelStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return UserChannelStateRow(
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      threadOrder: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_order'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      updatedByDeviceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}updated_by_device_id'],
      ),
      hiddenAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}hidden_at'],
      ),
      pinnedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}pinned_at'],
      ),
      pinnedThreads: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}pinned_threads'],
      )!,
    );
  }

  @override
  $UserChannelStatesTable createAlias(String alias) {
    return $UserChannelStatesTable(attachedDatabase, alias);
  }
}

class UserChannelStateRow extends DataClass
    implements Insertable<UserChannelStateRow> {
  /// 03 `user_channel_states.channel_id`.
  final String channelId;

  /// 03 `user_channel_states.thread_order` as a JSON array of thread IDs.
  final String threadOrder;

  /// 03 `user_channel_states.version`.
  final int version;

  /// 03 `user_channel_states.updated_by_device_id`.
  final String? updatedByDeviceId;

  /// 03 `user_channel_states.hidden_at` (PROJ-ARCHIVE, 01 6.22): set while the person archived
  /// the channel in the own sidebar; null while it shows.
  final DateTime? hiddenAt;

  /// 03 `user_channel_states.pinned_at` (FEAT-PIN-CHANNELS, 01 6.24): set while the person
  /// pinned the channel to the top of its space; null while it is not pinned.
  final DateTime? pinnedAt;

  /// 03 `user_channel_states.pinned_threads` as a JSON array of thread IDs, in pin order
  /// (FEAT-PIN-CHANNELS, 01 6.24).
  final String pinnedThreads;
  const UserChannelStateRow({
    required this.channelId,
    required this.threadOrder,
    required this.version,
    this.updatedByDeviceId,
    this.hiddenAt,
    this.pinnedAt,
    required this.pinnedThreads,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['channel_id'] = Variable<String>(channelId);
    map['thread_order'] = Variable<String>(threadOrder);
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || updatedByDeviceId != null) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId);
    }
    if (!nullToAbsent || hiddenAt != null) {
      map['hidden_at'] = Variable<DateTime>(hiddenAt);
    }
    if (!nullToAbsent || pinnedAt != null) {
      map['pinned_at'] = Variable<DateTime>(pinnedAt);
    }
    map['pinned_threads'] = Variable<String>(pinnedThreads);
    return map;
  }

  UserChannelStatesCompanion toCompanion(bool nullToAbsent) {
    return UserChannelStatesCompanion(
      channelId: Value(channelId),
      threadOrder: Value(threadOrder),
      version: Value(version),
      updatedByDeviceId: updatedByDeviceId == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedByDeviceId),
      hiddenAt: hiddenAt == null && nullToAbsent
          ? const Value.absent()
          : Value(hiddenAt),
      pinnedAt: pinnedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(pinnedAt),
      pinnedThreads: Value(pinnedThreads),
    );
  }

  factory UserChannelStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return UserChannelStateRow(
      channelId: serializer.fromJson<String>(json['channelId']),
      threadOrder: serializer.fromJson<String>(json['threadOrder']),
      version: serializer.fromJson<int>(json['version']),
      updatedByDeviceId: serializer.fromJson<String?>(
        json['updatedByDeviceId'],
      ),
      hiddenAt: serializer.fromJson<DateTime?>(json['hiddenAt']),
      pinnedAt: serializer.fromJson<DateTime?>(json['pinnedAt']),
      pinnedThreads: serializer.fromJson<String>(json['pinnedThreads']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'channelId': serializer.toJson<String>(channelId),
      'threadOrder': serializer.toJson<String>(threadOrder),
      'version': serializer.toJson<int>(version),
      'updatedByDeviceId': serializer.toJson<String?>(updatedByDeviceId),
      'hiddenAt': serializer.toJson<DateTime?>(hiddenAt),
      'pinnedAt': serializer.toJson<DateTime?>(pinnedAt),
      'pinnedThreads': serializer.toJson<String>(pinnedThreads),
    };
  }

  UserChannelStateRow copyWith({
    String? channelId,
    String? threadOrder,
    int? version,
    Value<String?> updatedByDeviceId = const Value.absent(),
    Value<DateTime?> hiddenAt = const Value.absent(),
    Value<DateTime?> pinnedAt = const Value.absent(),
    String? pinnedThreads,
  }) => UserChannelStateRow(
    channelId: channelId ?? this.channelId,
    threadOrder: threadOrder ?? this.threadOrder,
    version: version ?? this.version,
    updatedByDeviceId: updatedByDeviceId.present
        ? updatedByDeviceId.value
        : this.updatedByDeviceId,
    hiddenAt: hiddenAt.present ? hiddenAt.value : this.hiddenAt,
    pinnedAt: pinnedAt.present ? pinnedAt.value : this.pinnedAt,
    pinnedThreads: pinnedThreads ?? this.pinnedThreads,
  );
  UserChannelStateRow copyWithCompanion(UserChannelStatesCompanion data) {
    return UserChannelStateRow(
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      threadOrder: data.threadOrder.present
          ? data.threadOrder.value
          : this.threadOrder,
      version: data.version.present ? data.version.value : this.version,
      updatedByDeviceId: data.updatedByDeviceId.present
          ? data.updatedByDeviceId.value
          : this.updatedByDeviceId,
      hiddenAt: data.hiddenAt.present ? data.hiddenAt.value : this.hiddenAt,
      pinnedAt: data.pinnedAt.present ? data.pinnedAt.value : this.pinnedAt,
      pinnedThreads: data.pinnedThreads.present
          ? data.pinnedThreads.value
          : this.pinnedThreads,
    );
  }

  @override
  String toString() {
    return (StringBuffer('UserChannelStateRow(')
          ..write('channelId: $channelId, ')
          ..write('threadOrder: $threadOrder, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('hiddenAt: $hiddenAt, ')
          ..write('pinnedAt: $pinnedAt, ')
          ..write('pinnedThreads: $pinnedThreads')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    channelId,
    threadOrder,
    version,
    updatedByDeviceId,
    hiddenAt,
    pinnedAt,
    pinnedThreads,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is UserChannelStateRow &&
          other.channelId == this.channelId &&
          other.threadOrder == this.threadOrder &&
          other.version == this.version &&
          other.updatedByDeviceId == this.updatedByDeviceId &&
          other.hiddenAt == this.hiddenAt &&
          other.pinnedAt == this.pinnedAt &&
          other.pinnedThreads == this.pinnedThreads);
}

class UserChannelStatesCompanion extends UpdateCompanion<UserChannelStateRow> {
  final Value<String> channelId;
  final Value<String> threadOrder;
  final Value<int> version;
  final Value<String?> updatedByDeviceId;
  final Value<DateTime?> hiddenAt;
  final Value<DateTime?> pinnedAt;
  final Value<String> pinnedThreads;
  final Value<int> rowid;
  const UserChannelStatesCompanion({
    this.channelId = const Value.absent(),
    this.threadOrder = const Value.absent(),
    this.version = const Value.absent(),
    this.updatedByDeviceId = const Value.absent(),
    this.hiddenAt = const Value.absent(),
    this.pinnedAt = const Value.absent(),
    this.pinnedThreads = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  UserChannelStatesCompanion.insert({
    required String channelId,
    this.threadOrder = const Value.absent(),
    required int version,
    this.updatedByDeviceId = const Value.absent(),
    this.hiddenAt = const Value.absent(),
    this.pinnedAt = const Value.absent(),
    this.pinnedThreads = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : channelId = Value(channelId),
       version = Value(version);
  static Insertable<UserChannelStateRow> custom({
    Expression<String>? channelId,
    Expression<String>? threadOrder,
    Expression<int>? version,
    Expression<String>? updatedByDeviceId,
    Expression<DateTime>? hiddenAt,
    Expression<DateTime>? pinnedAt,
    Expression<String>? pinnedThreads,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (channelId != null) 'channel_id': channelId,
      if (threadOrder != null) 'thread_order': threadOrder,
      if (version != null) 'version': version,
      if (updatedByDeviceId != null) 'updated_by_device_id': updatedByDeviceId,
      if (hiddenAt != null) 'hidden_at': hiddenAt,
      if (pinnedAt != null) 'pinned_at': pinnedAt,
      if (pinnedThreads != null) 'pinned_threads': pinnedThreads,
      if (rowid != null) 'rowid': rowid,
    });
  }

  UserChannelStatesCompanion copyWith({
    Value<String>? channelId,
    Value<String>? threadOrder,
    Value<int>? version,
    Value<String?>? updatedByDeviceId,
    Value<DateTime?>? hiddenAt,
    Value<DateTime?>? pinnedAt,
    Value<String>? pinnedThreads,
    Value<int>? rowid,
  }) {
    return UserChannelStatesCompanion(
      channelId: channelId ?? this.channelId,
      threadOrder: threadOrder ?? this.threadOrder,
      version: version ?? this.version,
      updatedByDeviceId: updatedByDeviceId ?? this.updatedByDeviceId,
      hiddenAt: hiddenAt ?? this.hiddenAt,
      pinnedAt: pinnedAt ?? this.pinnedAt,
      pinnedThreads: pinnedThreads ?? this.pinnedThreads,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (threadOrder.present) {
      map['thread_order'] = Variable<String>(threadOrder.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (updatedByDeviceId.present) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId.value);
    }
    if (hiddenAt.present) {
      map['hidden_at'] = Variable<DateTime>(hiddenAt.value);
    }
    if (pinnedAt.present) {
      map['pinned_at'] = Variable<DateTime>(pinnedAt.value);
    }
    if (pinnedThreads.present) {
      map['pinned_threads'] = Variable<String>(pinnedThreads.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('UserChannelStatesCompanion(')
          ..write('channelId: $channelId, ')
          ..write('threadOrder: $threadOrder, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('hiddenAt: $hiddenAt, ')
          ..write('pinnedAt: $pinnedAt, ')
          ..write('pinnedThreads: $pinnedThreads, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ChannelsTable extends Channels
    with TableInfo<$ChannelsTable, ChannelRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ChannelsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _spaceIdMeta = const VerificationMeta(
    'spaceId',
  );
  @override
  late final GeneratedColumn<String> spaceId = GeneratedColumn<String>(
    'space_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _topicMeta = const VerificationMeta('topic');
  @override
  late final GeneratedColumn<String> topic = GeneratedColumn<String>(
    'topic',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sortKeyMeta = const VerificationMeta(
    'sortKey',
  );
  @override
  late final GeneratedColumn<String> sortKey = GeneratedColumn<String>(
    'sort_key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _effectiveOperatorAgentIdMeta =
      const VerificationMeta('effectiveOperatorAgentId');
  @override
  late final GeneratedColumn<String> effectiveOperatorAgentId =
      GeneratedColumn<String>(
        'effective_operator_agent_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _forumDefaultSortMeta = const VerificationMeta(
    'forumDefaultSort',
  );
  @override
  late final GeneratedColumn<String> forumDefaultSort = GeneratedColumn<String>(
    'forum_default_sort',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _defaultNotificationLevelMeta =
      const VerificationMeta('defaultNotificationLevel');
  @override
  late final GeneratedColumn<String> defaultNotificationLevel =
      GeneratedColumn<String>(
        'default_notification_level',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _readOnlyMeta = const VerificationMeta(
    'readOnly',
  );
  @override
  late final GeneratedColumn<bool> readOnly = GeneratedColumn<bool>(
    'read_only',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("read_only" IN (0, 1))',
    ),
  );
  static const VerificationMeta _mainThreadIdMeta = const VerificationMeta(
    'mainThreadId',
  );
  @override
  late final GeneratedColumn<String> mainThreadId = GeneratedColumn<String>(
    'main_thread_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _dmParticipantIdsMeta = const VerificationMeta(
    'dmParticipantIds',
  );
  @override
  late final GeneratedColumn<String> dmParticipantIds = GeneratedColumn<String>(
    'dm_participant_ids',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _archivedAtMeta = const VerificationMeta(
    'archivedAt',
  );
  @override
  late final GeneratedColumn<DateTime> archivedAt = GeneratedColumn<DateTime>(
    'archived_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _settingsVersionMeta = const VerificationMeta(
    'settingsVersion',
  );
  @override
  late final GeneratedColumn<int> settingsVersion = GeneratedColumn<int>(
    'settings_version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _projectBoundMeta = const VerificationMeta(
    'projectBound',
  );
  @override
  late final GeneratedColumn<bool> projectBound = GeneratedColumn<bool>(
    'project_bound',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("project_bound" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  static const VerificationMeta _allowAutonomousRunsMeta =
      const VerificationMeta('allowAutonomousRuns');
  @override
  late final GeneratedColumn<bool> allowAutonomousRuns = GeneratedColumn<bool>(
    'allow_autonomous_runs',
    aliasedName,
    true,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("allow_autonomous_runs" IN (0, 1))',
    ),
  );
  static const VerificationMeta _levelMeta = const VerificationMeta('level');
  @override
  late final GeneratedColumn<String> level = GeneratedColumn<String>(
    'level',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _capabilitiesMeta = const VerificationMeta(
    'capabilities',
  );
  @override
  late final GeneratedColumn<String> capabilities = GeneratedColumn<String>(
    'capabilities',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
    defaultValue: const Constant('[]'),
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    spaceId,
    kind,
    name,
    topic,
    sortKey,
    effectiveOperatorAgentId,
    forumDefaultSort,
    defaultNotificationLevel,
    readOnly,
    mainThreadId,
    dmParticipantIds,
    createdAt,
    archivedAt,
    version,
    settingsVersion,
    projectBound,
    allowAutonomousRuns,
    level,
    capabilities,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'channels';
  @override
  VerificationContext validateIntegrity(
    Insertable<ChannelRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('space_id')) {
      context.handle(
        _spaceIdMeta,
        spaceId.isAcceptableOrUnknown(data['space_id']!, _spaceIdMeta),
      );
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('name')) {
      context.handle(
        _nameMeta,
        name.isAcceptableOrUnknown(data['name']!, _nameMeta),
      );
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('topic')) {
      context.handle(
        _topicMeta,
        topic.isAcceptableOrUnknown(data['topic']!, _topicMeta),
      );
    } else if (isInserting) {
      context.missing(_topicMeta);
    }
    if (data.containsKey('sort_key')) {
      context.handle(
        _sortKeyMeta,
        sortKey.isAcceptableOrUnknown(data['sort_key']!, _sortKeyMeta),
      );
    } else if (isInserting) {
      context.missing(_sortKeyMeta);
    }
    if (data.containsKey('effective_operator_agent_id')) {
      context.handle(
        _effectiveOperatorAgentIdMeta,
        effectiveOperatorAgentId.isAcceptableOrUnknown(
          data['effective_operator_agent_id']!,
          _effectiveOperatorAgentIdMeta,
        ),
      );
    }
    if (data.containsKey('forum_default_sort')) {
      context.handle(
        _forumDefaultSortMeta,
        forumDefaultSort.isAcceptableOrUnknown(
          data['forum_default_sort']!,
          _forumDefaultSortMeta,
        ),
      );
    }
    if (data.containsKey('default_notification_level')) {
      context.handle(
        _defaultNotificationLevelMeta,
        defaultNotificationLevel.isAcceptableOrUnknown(
          data['default_notification_level']!,
          _defaultNotificationLevelMeta,
        ),
      );
    }
    if (data.containsKey('read_only')) {
      context.handle(
        _readOnlyMeta,
        readOnly.isAcceptableOrUnknown(data['read_only']!, _readOnlyMeta),
      );
    } else if (isInserting) {
      context.missing(_readOnlyMeta);
    }
    if (data.containsKey('main_thread_id')) {
      context.handle(
        _mainThreadIdMeta,
        mainThreadId.isAcceptableOrUnknown(
          data['main_thread_id']!,
          _mainThreadIdMeta,
        ),
      );
    }
    if (data.containsKey('dm_participant_ids')) {
      context.handle(
        _dmParticipantIdsMeta,
        dmParticipantIds.isAcceptableOrUnknown(
          data['dm_participant_ids']!,
          _dmParticipantIdsMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_dmParticipantIdsMeta);
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('archived_at')) {
      context.handle(
        _archivedAtMeta,
        archivedAt.isAcceptableOrUnknown(data['archived_at']!, _archivedAtMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('settings_version')) {
      context.handle(
        _settingsVersionMeta,
        settingsVersion.isAcceptableOrUnknown(
          data['settings_version']!,
          _settingsVersionMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_settingsVersionMeta);
    }
    if (data.containsKey('project_bound')) {
      context.handle(
        _projectBoundMeta,
        projectBound.isAcceptableOrUnknown(
          data['project_bound']!,
          _projectBoundMeta,
        ),
      );
    }
    if (data.containsKey('allow_autonomous_runs')) {
      context.handle(
        _allowAutonomousRunsMeta,
        allowAutonomousRuns.isAcceptableOrUnknown(
          data['allow_autonomous_runs']!,
          _allowAutonomousRunsMeta,
        ),
      );
    }
    if (data.containsKey('level')) {
      context.handle(
        _levelMeta,
        level.isAcceptableOrUnknown(data['level']!, _levelMeta),
      );
    }
    if (data.containsKey('capabilities')) {
      context.handle(
        _capabilitiesMeta,
        capabilities.isAcceptableOrUnknown(
          data['capabilities']!,
          _capabilitiesMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ChannelRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ChannelRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      spaceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}space_id'],
      ),
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      name: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}name'],
      )!,
      topic: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}topic'],
      )!,
      sortKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sort_key'],
      )!,
      effectiveOperatorAgentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}effective_operator_agent_id'],
      ),
      forumDefaultSort: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}forum_default_sort'],
      ),
      defaultNotificationLevel: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}default_notification_level'],
      ),
      readOnly: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}read_only'],
      )!,
      mainThreadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}main_thread_id'],
      ),
      dmParticipantIds: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}dm_participant_ids'],
      )!,
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      archivedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}archived_at'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      settingsVersion: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}settings_version'],
      )!,
      projectBound: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}project_bound'],
      )!,
      allowAutonomousRuns: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}allow_autonomous_runs'],
      ),
      level: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}level'],
      ),
      capabilities: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}capabilities'],
      )!,
    );
  }

  @override
  $ChannelsTable createAlias(String alias) {
    return $ChannelsTable(attachedDatabase, alias);
  }
}

class ChannelRow extends DataClass implements Insertable<ChannelRow> {
  /// 03 `channels.id`.
  final String id;

  /// 03 `channels.space_id`; null exactly for direct messages.
  final String? spaceId;

  /// 03 `channels.kind`.
  final String kind;

  /// 03 `channels.name`.
  final String name;

  /// 03 `channels.topic`.
  final String topic;

  /// 03 `channels.sort_key`.
  final String sortKey;

  /// API `ChannelOperator.effective_agent_id` (15 6.1 "effective operator as a column").
  final String? effectiveOperatorAgentId;

  /// 03 `channels.forum_default_sort`.
  final String? forumDefaultSort;

  /// 03 `channels.default_notification_level`.
  final String? defaultNotificationLevel;

  /// 03 `channels.read_only`.
  final bool readOnly;

  /// API `Channel.main_thread_id`.
  final String? mainThreadId;

  /// 03 `dm_participants` of a direct message as a JSON array of principal IDs.
  final String dmParticipantIds;

  /// 03 `channels.created_at`.
  final DateTime createdAt;

  /// 03 `channels.archived_at`.
  final DateTime? archivedAt;

  /// 03 `channels.version`.
  final int version;

  /// 03 `channels.settings_version`.
  final int settingsVersion;

  /// API `Channel.project_bound` (03 `project_bindings`, R-DM-54): whether a project binding
  /// exists, so the sidebar shows a project forum (01 6.8 item 11). False in a row of a version
  /// before 6 until the snapshot that the migration asks for (M4-40).
  final bool projectBound;

  /// API `Channel.allow_autonomous_runs` (03 `channels`, 09 5.8.6, stage AR): whether persons
  /// other than owners may let agents run on alone here. The sync snapshot and the channel
  /// events carry no such member, so a channel stored from them keeps the value it had (null
  /// at first); `getChannel`, `listSpaceChannels` and the switch's answer fill it
  /// ([StructureDao.putChannelAutonomousRuns]). Null also from a server before stage AR
  /// (01 6.21 item 5, AR-08).
  final bool? allowAutonomousRuns;

  /// API `ChannelView.level`; null until delivered.
  final String? level;

  /// API `ChannelView.capabilities` as a JSON array of codes.
  final String capabilities;
  const ChannelRow({
    required this.id,
    this.spaceId,
    required this.kind,
    required this.name,
    required this.topic,
    required this.sortKey,
    this.effectiveOperatorAgentId,
    this.forumDefaultSort,
    this.defaultNotificationLevel,
    required this.readOnly,
    this.mainThreadId,
    required this.dmParticipantIds,
    required this.createdAt,
    this.archivedAt,
    required this.version,
    required this.settingsVersion,
    required this.projectBound,
    this.allowAutonomousRuns,
    this.level,
    required this.capabilities,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    if (!nullToAbsent || spaceId != null) {
      map['space_id'] = Variable<String>(spaceId);
    }
    map['kind'] = Variable<String>(kind);
    map['name'] = Variable<String>(name);
    map['topic'] = Variable<String>(topic);
    map['sort_key'] = Variable<String>(sortKey);
    if (!nullToAbsent || effectiveOperatorAgentId != null) {
      map['effective_operator_agent_id'] = Variable<String>(
        effectiveOperatorAgentId,
      );
    }
    if (!nullToAbsent || forumDefaultSort != null) {
      map['forum_default_sort'] = Variable<String>(forumDefaultSort);
    }
    if (!nullToAbsent || defaultNotificationLevel != null) {
      map['default_notification_level'] = Variable<String>(
        defaultNotificationLevel,
      );
    }
    map['read_only'] = Variable<bool>(readOnly);
    if (!nullToAbsent || mainThreadId != null) {
      map['main_thread_id'] = Variable<String>(mainThreadId);
    }
    map['dm_participant_ids'] = Variable<String>(dmParticipantIds);
    map['created_at'] = Variable<DateTime>(createdAt);
    if (!nullToAbsent || archivedAt != null) {
      map['archived_at'] = Variable<DateTime>(archivedAt);
    }
    map['version'] = Variable<int>(version);
    map['settings_version'] = Variable<int>(settingsVersion);
    map['project_bound'] = Variable<bool>(projectBound);
    if (!nullToAbsent || allowAutonomousRuns != null) {
      map['allow_autonomous_runs'] = Variable<bool>(allowAutonomousRuns);
    }
    if (!nullToAbsent || level != null) {
      map['level'] = Variable<String>(level);
    }
    map['capabilities'] = Variable<String>(capabilities);
    return map;
  }

  ChannelsCompanion toCompanion(bool nullToAbsent) {
    return ChannelsCompanion(
      id: Value(id),
      spaceId: spaceId == null && nullToAbsent
          ? const Value.absent()
          : Value(spaceId),
      kind: Value(kind),
      name: Value(name),
      topic: Value(topic),
      sortKey: Value(sortKey),
      effectiveOperatorAgentId: effectiveOperatorAgentId == null && nullToAbsent
          ? const Value.absent()
          : Value(effectiveOperatorAgentId),
      forumDefaultSort: forumDefaultSort == null && nullToAbsent
          ? const Value.absent()
          : Value(forumDefaultSort),
      defaultNotificationLevel: defaultNotificationLevel == null && nullToAbsent
          ? const Value.absent()
          : Value(defaultNotificationLevel),
      readOnly: Value(readOnly),
      mainThreadId: mainThreadId == null && nullToAbsent
          ? const Value.absent()
          : Value(mainThreadId),
      dmParticipantIds: Value(dmParticipantIds),
      createdAt: Value(createdAt),
      archivedAt: archivedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(archivedAt),
      version: Value(version),
      settingsVersion: Value(settingsVersion),
      projectBound: Value(projectBound),
      allowAutonomousRuns: allowAutonomousRuns == null && nullToAbsent
          ? const Value.absent()
          : Value(allowAutonomousRuns),
      level: level == null && nullToAbsent
          ? const Value.absent()
          : Value(level),
      capabilities: Value(capabilities),
    );
  }

  factory ChannelRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ChannelRow(
      id: serializer.fromJson<String>(json['id']),
      spaceId: serializer.fromJson<String?>(json['spaceId']),
      kind: serializer.fromJson<String>(json['kind']),
      name: serializer.fromJson<String>(json['name']),
      topic: serializer.fromJson<String>(json['topic']),
      sortKey: serializer.fromJson<String>(json['sortKey']),
      effectiveOperatorAgentId: serializer.fromJson<String?>(
        json['effectiveOperatorAgentId'],
      ),
      forumDefaultSort: serializer.fromJson<String?>(json['forumDefaultSort']),
      defaultNotificationLevel: serializer.fromJson<String?>(
        json['defaultNotificationLevel'],
      ),
      readOnly: serializer.fromJson<bool>(json['readOnly']),
      mainThreadId: serializer.fromJson<String?>(json['mainThreadId']),
      dmParticipantIds: serializer.fromJson<String>(json['dmParticipantIds']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      archivedAt: serializer.fromJson<DateTime?>(json['archivedAt']),
      version: serializer.fromJson<int>(json['version']),
      settingsVersion: serializer.fromJson<int>(json['settingsVersion']),
      projectBound: serializer.fromJson<bool>(json['projectBound']),
      allowAutonomousRuns: serializer.fromJson<bool?>(
        json['allowAutonomousRuns'],
      ),
      level: serializer.fromJson<String?>(json['level']),
      capabilities: serializer.fromJson<String>(json['capabilities']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'spaceId': serializer.toJson<String?>(spaceId),
      'kind': serializer.toJson<String>(kind),
      'name': serializer.toJson<String>(name),
      'topic': serializer.toJson<String>(topic),
      'sortKey': serializer.toJson<String>(sortKey),
      'effectiveOperatorAgentId': serializer.toJson<String?>(
        effectiveOperatorAgentId,
      ),
      'forumDefaultSort': serializer.toJson<String?>(forumDefaultSort),
      'defaultNotificationLevel': serializer.toJson<String?>(
        defaultNotificationLevel,
      ),
      'readOnly': serializer.toJson<bool>(readOnly),
      'mainThreadId': serializer.toJson<String?>(mainThreadId),
      'dmParticipantIds': serializer.toJson<String>(dmParticipantIds),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'archivedAt': serializer.toJson<DateTime?>(archivedAt),
      'version': serializer.toJson<int>(version),
      'settingsVersion': serializer.toJson<int>(settingsVersion),
      'projectBound': serializer.toJson<bool>(projectBound),
      'allowAutonomousRuns': serializer.toJson<bool?>(allowAutonomousRuns),
      'level': serializer.toJson<String?>(level),
      'capabilities': serializer.toJson<String>(capabilities),
    };
  }

  ChannelRow copyWith({
    String? id,
    Value<String?> spaceId = const Value.absent(),
    String? kind,
    String? name,
    String? topic,
    String? sortKey,
    Value<String?> effectiveOperatorAgentId = const Value.absent(),
    Value<String?> forumDefaultSort = const Value.absent(),
    Value<String?> defaultNotificationLevel = const Value.absent(),
    bool? readOnly,
    Value<String?> mainThreadId = const Value.absent(),
    String? dmParticipantIds,
    DateTime? createdAt,
    Value<DateTime?> archivedAt = const Value.absent(),
    int? version,
    int? settingsVersion,
    bool? projectBound,
    Value<bool?> allowAutonomousRuns = const Value.absent(),
    Value<String?> level = const Value.absent(),
    String? capabilities,
  }) => ChannelRow(
    id: id ?? this.id,
    spaceId: spaceId.present ? spaceId.value : this.spaceId,
    kind: kind ?? this.kind,
    name: name ?? this.name,
    topic: topic ?? this.topic,
    sortKey: sortKey ?? this.sortKey,
    effectiveOperatorAgentId: effectiveOperatorAgentId.present
        ? effectiveOperatorAgentId.value
        : this.effectiveOperatorAgentId,
    forumDefaultSort: forumDefaultSort.present
        ? forumDefaultSort.value
        : this.forumDefaultSort,
    defaultNotificationLevel: defaultNotificationLevel.present
        ? defaultNotificationLevel.value
        : this.defaultNotificationLevel,
    readOnly: readOnly ?? this.readOnly,
    mainThreadId: mainThreadId.present ? mainThreadId.value : this.mainThreadId,
    dmParticipantIds: dmParticipantIds ?? this.dmParticipantIds,
    createdAt: createdAt ?? this.createdAt,
    archivedAt: archivedAt.present ? archivedAt.value : this.archivedAt,
    version: version ?? this.version,
    settingsVersion: settingsVersion ?? this.settingsVersion,
    projectBound: projectBound ?? this.projectBound,
    allowAutonomousRuns: allowAutonomousRuns.present
        ? allowAutonomousRuns.value
        : this.allowAutonomousRuns,
    level: level.present ? level.value : this.level,
    capabilities: capabilities ?? this.capabilities,
  );
  ChannelRow copyWithCompanion(ChannelsCompanion data) {
    return ChannelRow(
      id: data.id.present ? data.id.value : this.id,
      spaceId: data.spaceId.present ? data.spaceId.value : this.spaceId,
      kind: data.kind.present ? data.kind.value : this.kind,
      name: data.name.present ? data.name.value : this.name,
      topic: data.topic.present ? data.topic.value : this.topic,
      sortKey: data.sortKey.present ? data.sortKey.value : this.sortKey,
      effectiveOperatorAgentId: data.effectiveOperatorAgentId.present
          ? data.effectiveOperatorAgentId.value
          : this.effectiveOperatorAgentId,
      forumDefaultSort: data.forumDefaultSort.present
          ? data.forumDefaultSort.value
          : this.forumDefaultSort,
      defaultNotificationLevel: data.defaultNotificationLevel.present
          ? data.defaultNotificationLevel.value
          : this.defaultNotificationLevel,
      readOnly: data.readOnly.present ? data.readOnly.value : this.readOnly,
      mainThreadId: data.mainThreadId.present
          ? data.mainThreadId.value
          : this.mainThreadId,
      dmParticipantIds: data.dmParticipantIds.present
          ? data.dmParticipantIds.value
          : this.dmParticipantIds,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      archivedAt: data.archivedAt.present
          ? data.archivedAt.value
          : this.archivedAt,
      version: data.version.present ? data.version.value : this.version,
      settingsVersion: data.settingsVersion.present
          ? data.settingsVersion.value
          : this.settingsVersion,
      projectBound: data.projectBound.present
          ? data.projectBound.value
          : this.projectBound,
      allowAutonomousRuns: data.allowAutonomousRuns.present
          ? data.allowAutonomousRuns.value
          : this.allowAutonomousRuns,
      level: data.level.present ? data.level.value : this.level,
      capabilities: data.capabilities.present
          ? data.capabilities.value
          : this.capabilities,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ChannelRow(')
          ..write('id: $id, ')
          ..write('spaceId: $spaceId, ')
          ..write('kind: $kind, ')
          ..write('name: $name, ')
          ..write('topic: $topic, ')
          ..write('sortKey: $sortKey, ')
          ..write('effectiveOperatorAgentId: $effectiveOperatorAgentId, ')
          ..write('forumDefaultSort: $forumDefaultSort, ')
          ..write('defaultNotificationLevel: $defaultNotificationLevel, ')
          ..write('readOnly: $readOnly, ')
          ..write('mainThreadId: $mainThreadId, ')
          ..write('dmParticipantIds: $dmParticipantIds, ')
          ..write('createdAt: $createdAt, ')
          ..write('archivedAt: $archivedAt, ')
          ..write('version: $version, ')
          ..write('settingsVersion: $settingsVersion, ')
          ..write('projectBound: $projectBound, ')
          ..write('allowAutonomousRuns: $allowAutonomousRuns, ')
          ..write('level: $level, ')
          ..write('capabilities: $capabilities')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    spaceId,
    kind,
    name,
    topic,
    sortKey,
    effectiveOperatorAgentId,
    forumDefaultSort,
    defaultNotificationLevel,
    readOnly,
    mainThreadId,
    dmParticipantIds,
    createdAt,
    archivedAt,
    version,
    settingsVersion,
    projectBound,
    allowAutonomousRuns,
    level,
    capabilities,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ChannelRow &&
          other.id == this.id &&
          other.spaceId == this.spaceId &&
          other.kind == this.kind &&
          other.name == this.name &&
          other.topic == this.topic &&
          other.sortKey == this.sortKey &&
          other.effectiveOperatorAgentId == this.effectiveOperatorAgentId &&
          other.forumDefaultSort == this.forumDefaultSort &&
          other.defaultNotificationLevel == this.defaultNotificationLevel &&
          other.readOnly == this.readOnly &&
          other.mainThreadId == this.mainThreadId &&
          other.dmParticipantIds == this.dmParticipantIds &&
          other.createdAt == this.createdAt &&
          other.archivedAt == this.archivedAt &&
          other.version == this.version &&
          other.settingsVersion == this.settingsVersion &&
          other.projectBound == this.projectBound &&
          other.allowAutonomousRuns == this.allowAutonomousRuns &&
          other.level == this.level &&
          other.capabilities == this.capabilities);
}

class ChannelsCompanion extends UpdateCompanion<ChannelRow> {
  final Value<String> id;
  final Value<String?> spaceId;
  final Value<String> kind;
  final Value<String> name;
  final Value<String> topic;
  final Value<String> sortKey;
  final Value<String?> effectiveOperatorAgentId;
  final Value<String?> forumDefaultSort;
  final Value<String?> defaultNotificationLevel;
  final Value<bool> readOnly;
  final Value<String?> mainThreadId;
  final Value<String> dmParticipantIds;
  final Value<DateTime> createdAt;
  final Value<DateTime?> archivedAt;
  final Value<int> version;
  final Value<int> settingsVersion;
  final Value<bool> projectBound;
  final Value<bool?> allowAutonomousRuns;
  final Value<String?> level;
  final Value<String> capabilities;
  final Value<int> rowid;
  const ChannelsCompanion({
    this.id = const Value.absent(),
    this.spaceId = const Value.absent(),
    this.kind = const Value.absent(),
    this.name = const Value.absent(),
    this.topic = const Value.absent(),
    this.sortKey = const Value.absent(),
    this.effectiveOperatorAgentId = const Value.absent(),
    this.forumDefaultSort = const Value.absent(),
    this.defaultNotificationLevel = const Value.absent(),
    this.readOnly = const Value.absent(),
    this.mainThreadId = const Value.absent(),
    this.dmParticipantIds = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.archivedAt = const Value.absent(),
    this.version = const Value.absent(),
    this.settingsVersion = const Value.absent(),
    this.projectBound = const Value.absent(),
    this.allowAutonomousRuns = const Value.absent(),
    this.level = const Value.absent(),
    this.capabilities = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ChannelsCompanion.insert({
    required String id,
    this.spaceId = const Value.absent(),
    required String kind,
    required String name,
    required String topic,
    required String sortKey,
    this.effectiveOperatorAgentId = const Value.absent(),
    this.forumDefaultSort = const Value.absent(),
    this.defaultNotificationLevel = const Value.absent(),
    required bool readOnly,
    this.mainThreadId = const Value.absent(),
    required String dmParticipantIds,
    required DateTime createdAt,
    this.archivedAt = const Value.absent(),
    required int version,
    required int settingsVersion,
    this.projectBound = const Value.absent(),
    this.allowAutonomousRuns = const Value.absent(),
    this.level = const Value.absent(),
    this.capabilities = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       kind = Value(kind),
       name = Value(name),
       topic = Value(topic),
       sortKey = Value(sortKey),
       readOnly = Value(readOnly),
       dmParticipantIds = Value(dmParticipantIds),
       createdAt = Value(createdAt),
       version = Value(version),
       settingsVersion = Value(settingsVersion);
  static Insertable<ChannelRow> custom({
    Expression<String>? id,
    Expression<String>? spaceId,
    Expression<String>? kind,
    Expression<String>? name,
    Expression<String>? topic,
    Expression<String>? sortKey,
    Expression<String>? effectiveOperatorAgentId,
    Expression<String>? forumDefaultSort,
    Expression<String>? defaultNotificationLevel,
    Expression<bool>? readOnly,
    Expression<String>? mainThreadId,
    Expression<String>? dmParticipantIds,
    Expression<DateTime>? createdAt,
    Expression<DateTime>? archivedAt,
    Expression<int>? version,
    Expression<int>? settingsVersion,
    Expression<bool>? projectBound,
    Expression<bool>? allowAutonomousRuns,
    Expression<String>? level,
    Expression<String>? capabilities,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (spaceId != null) 'space_id': spaceId,
      if (kind != null) 'kind': kind,
      if (name != null) 'name': name,
      if (topic != null) 'topic': topic,
      if (sortKey != null) 'sort_key': sortKey,
      if (effectiveOperatorAgentId != null)
        'effective_operator_agent_id': effectiveOperatorAgentId,
      if (forumDefaultSort != null) 'forum_default_sort': forumDefaultSort,
      if (defaultNotificationLevel != null)
        'default_notification_level': defaultNotificationLevel,
      if (readOnly != null) 'read_only': readOnly,
      if (mainThreadId != null) 'main_thread_id': mainThreadId,
      if (dmParticipantIds != null) 'dm_participant_ids': dmParticipantIds,
      if (createdAt != null) 'created_at': createdAt,
      if (archivedAt != null) 'archived_at': archivedAt,
      if (version != null) 'version': version,
      if (settingsVersion != null) 'settings_version': settingsVersion,
      if (projectBound != null) 'project_bound': projectBound,
      if (allowAutonomousRuns != null)
        'allow_autonomous_runs': allowAutonomousRuns,
      if (level != null) 'level': level,
      if (capabilities != null) 'capabilities': capabilities,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ChannelsCompanion copyWith({
    Value<String>? id,
    Value<String?>? spaceId,
    Value<String>? kind,
    Value<String>? name,
    Value<String>? topic,
    Value<String>? sortKey,
    Value<String?>? effectiveOperatorAgentId,
    Value<String?>? forumDefaultSort,
    Value<String?>? defaultNotificationLevel,
    Value<bool>? readOnly,
    Value<String?>? mainThreadId,
    Value<String>? dmParticipantIds,
    Value<DateTime>? createdAt,
    Value<DateTime?>? archivedAt,
    Value<int>? version,
    Value<int>? settingsVersion,
    Value<bool>? projectBound,
    Value<bool?>? allowAutonomousRuns,
    Value<String?>? level,
    Value<String>? capabilities,
    Value<int>? rowid,
  }) {
    return ChannelsCompanion(
      id: id ?? this.id,
      spaceId: spaceId ?? this.spaceId,
      kind: kind ?? this.kind,
      name: name ?? this.name,
      topic: topic ?? this.topic,
      sortKey: sortKey ?? this.sortKey,
      effectiveOperatorAgentId:
          effectiveOperatorAgentId ?? this.effectiveOperatorAgentId,
      forumDefaultSort: forumDefaultSort ?? this.forumDefaultSort,
      defaultNotificationLevel:
          defaultNotificationLevel ?? this.defaultNotificationLevel,
      readOnly: readOnly ?? this.readOnly,
      mainThreadId: mainThreadId ?? this.mainThreadId,
      dmParticipantIds: dmParticipantIds ?? this.dmParticipantIds,
      createdAt: createdAt ?? this.createdAt,
      archivedAt: archivedAt ?? this.archivedAt,
      version: version ?? this.version,
      settingsVersion: settingsVersion ?? this.settingsVersion,
      projectBound: projectBound ?? this.projectBound,
      allowAutonomousRuns: allowAutonomousRuns ?? this.allowAutonomousRuns,
      level: level ?? this.level,
      capabilities: capabilities ?? this.capabilities,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (spaceId.present) {
      map['space_id'] = Variable<String>(spaceId.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (topic.present) {
      map['topic'] = Variable<String>(topic.value);
    }
    if (sortKey.present) {
      map['sort_key'] = Variable<String>(sortKey.value);
    }
    if (effectiveOperatorAgentId.present) {
      map['effective_operator_agent_id'] = Variable<String>(
        effectiveOperatorAgentId.value,
      );
    }
    if (forumDefaultSort.present) {
      map['forum_default_sort'] = Variable<String>(forumDefaultSort.value);
    }
    if (defaultNotificationLevel.present) {
      map['default_notification_level'] = Variable<String>(
        defaultNotificationLevel.value,
      );
    }
    if (readOnly.present) {
      map['read_only'] = Variable<bool>(readOnly.value);
    }
    if (mainThreadId.present) {
      map['main_thread_id'] = Variable<String>(mainThreadId.value);
    }
    if (dmParticipantIds.present) {
      map['dm_participant_ids'] = Variable<String>(dmParticipantIds.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (archivedAt.present) {
      map['archived_at'] = Variable<DateTime>(archivedAt.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (settingsVersion.present) {
      map['settings_version'] = Variable<int>(settingsVersion.value);
    }
    if (projectBound.present) {
      map['project_bound'] = Variable<bool>(projectBound.value);
    }
    if (allowAutonomousRuns.present) {
      map['allow_autonomous_runs'] = Variable<bool>(allowAutonomousRuns.value);
    }
    if (level.present) {
      map['level'] = Variable<String>(level.value);
    }
    if (capabilities.present) {
      map['capabilities'] = Variable<String>(capabilities.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ChannelsCompanion(')
          ..write('id: $id, ')
          ..write('spaceId: $spaceId, ')
          ..write('kind: $kind, ')
          ..write('name: $name, ')
          ..write('topic: $topic, ')
          ..write('sortKey: $sortKey, ')
          ..write('effectiveOperatorAgentId: $effectiveOperatorAgentId, ')
          ..write('forumDefaultSort: $forumDefaultSort, ')
          ..write('defaultNotificationLevel: $defaultNotificationLevel, ')
          ..write('readOnly: $readOnly, ')
          ..write('mainThreadId: $mainThreadId, ')
          ..write('dmParticipantIds: $dmParticipantIds, ')
          ..write('createdAt: $createdAt, ')
          ..write('archivedAt: $archivedAt, ')
          ..write('version: $version, ')
          ..write('settingsVersion: $settingsVersion, ')
          ..write('projectBound: $projectBound, ')
          ..write('allowAutonomousRuns: $allowAutonomousRuns, ')
          ..write('level: $level, ')
          ..write('capabilities: $capabilities, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ChannelOperatorsTable extends ChannelOperators
    with TableInfo<$ChannelOperatorsTable, ChannelOperatorRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ChannelOperatorsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _operatorModeMeta = const VerificationMeta(
    'operatorMode',
  );
  @override
  late final GeneratedColumn<String> operatorMode = GeneratedColumn<String>(
    'operator_mode',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _operatorAgentIdMeta = const VerificationMeta(
    'operatorAgentId',
  );
  @override
  late final GeneratedColumn<String> operatorAgentId = GeneratedColumn<String>(
    'operator_agent_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    channelId,
    operatorMode,
    operatorAgentId,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'channel_operators';
  @override
  VerificationContext validateIntegrity(
    Insertable<ChannelOperatorRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('operator_mode')) {
      context.handle(
        _operatorModeMeta,
        operatorMode.isAcceptableOrUnknown(
          data['operator_mode']!,
          _operatorModeMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_operatorModeMeta);
    }
    if (data.containsKey('operator_agent_id')) {
      context.handle(
        _operatorAgentIdMeta,
        operatorAgentId.isAcceptableOrUnknown(
          data['operator_agent_id']!,
          _operatorAgentIdMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {channelId};
  @override
  ChannelOperatorRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ChannelOperatorRow(
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      operatorMode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}operator_mode'],
      )!,
      operatorAgentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}operator_agent_id'],
      ),
    );
  }

  @override
  $ChannelOperatorsTable createAlias(String alias) {
    return $ChannelOperatorsTable(attachedDatabase, alias);
  }
}

class ChannelOperatorRow extends DataClass
    implements Insertable<ChannelOperatorRow> {
  /// The channel.
  final String channelId;

  /// API `ChannelOperator.mode`.
  final String operatorMode;

  /// 03 `channels.operator_agent_id`.
  final String? operatorAgentId;
  const ChannelOperatorRow({
    required this.channelId,
    required this.operatorMode,
    this.operatorAgentId,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['channel_id'] = Variable<String>(channelId);
    map['operator_mode'] = Variable<String>(operatorMode);
    if (!nullToAbsent || operatorAgentId != null) {
      map['operator_agent_id'] = Variable<String>(operatorAgentId);
    }
    return map;
  }

  ChannelOperatorsCompanion toCompanion(bool nullToAbsent) {
    return ChannelOperatorsCompanion(
      channelId: Value(channelId),
      operatorMode: Value(operatorMode),
      operatorAgentId: operatorAgentId == null && nullToAbsent
          ? const Value.absent()
          : Value(operatorAgentId),
    );
  }

  factory ChannelOperatorRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ChannelOperatorRow(
      channelId: serializer.fromJson<String>(json['channelId']),
      operatorMode: serializer.fromJson<String>(json['operatorMode']),
      operatorAgentId: serializer.fromJson<String?>(json['operatorAgentId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'channelId': serializer.toJson<String>(channelId),
      'operatorMode': serializer.toJson<String>(operatorMode),
      'operatorAgentId': serializer.toJson<String?>(operatorAgentId),
    };
  }

  ChannelOperatorRow copyWith({
    String? channelId,
    String? operatorMode,
    Value<String?> operatorAgentId = const Value.absent(),
  }) => ChannelOperatorRow(
    channelId: channelId ?? this.channelId,
    operatorMode: operatorMode ?? this.operatorMode,
    operatorAgentId: operatorAgentId.present
        ? operatorAgentId.value
        : this.operatorAgentId,
  );
  ChannelOperatorRow copyWithCompanion(ChannelOperatorsCompanion data) {
    return ChannelOperatorRow(
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      operatorMode: data.operatorMode.present
          ? data.operatorMode.value
          : this.operatorMode,
      operatorAgentId: data.operatorAgentId.present
          ? data.operatorAgentId.value
          : this.operatorAgentId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ChannelOperatorRow(')
          ..write('channelId: $channelId, ')
          ..write('operatorMode: $operatorMode, ')
          ..write('operatorAgentId: $operatorAgentId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(channelId, operatorMode, operatorAgentId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ChannelOperatorRow &&
          other.channelId == this.channelId &&
          other.operatorMode == this.operatorMode &&
          other.operatorAgentId == this.operatorAgentId);
}

class ChannelOperatorsCompanion extends UpdateCompanion<ChannelOperatorRow> {
  final Value<String> channelId;
  final Value<String> operatorMode;
  final Value<String?> operatorAgentId;
  final Value<int> rowid;
  const ChannelOperatorsCompanion({
    this.channelId = const Value.absent(),
    this.operatorMode = const Value.absent(),
    this.operatorAgentId = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ChannelOperatorsCompanion.insert({
    required String channelId,
    required String operatorMode,
    this.operatorAgentId = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : channelId = Value(channelId),
       operatorMode = Value(operatorMode);
  static Insertable<ChannelOperatorRow> custom({
    Expression<String>? channelId,
    Expression<String>? operatorMode,
    Expression<String>? operatorAgentId,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (channelId != null) 'channel_id': channelId,
      if (operatorMode != null) 'operator_mode': operatorMode,
      if (operatorAgentId != null) 'operator_agent_id': operatorAgentId,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ChannelOperatorsCompanion copyWith({
    Value<String>? channelId,
    Value<String>? operatorMode,
    Value<String?>? operatorAgentId,
    Value<int>? rowid,
  }) {
    return ChannelOperatorsCompanion(
      channelId: channelId ?? this.channelId,
      operatorMode: operatorMode ?? this.operatorMode,
      operatorAgentId: operatorAgentId ?? this.operatorAgentId,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (operatorMode.present) {
      map['operator_mode'] = Variable<String>(operatorMode.value);
    }
    if (operatorAgentId.present) {
      map['operator_agent_id'] = Variable<String>(operatorAgentId.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ChannelOperatorsCompanion(')
          ..write('channelId: $channelId, ')
          ..write('operatorMode: $operatorMode, ')
          ..write('operatorAgentId: $operatorAgentId, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ForumTagsTable extends ForumTags
    with TableInfo<$ForumTagsTable, ForumTagRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ForumTagsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _colorMeta = const VerificationMeta('color');
  @override
  late final GeneratedColumn<String> color = GeneratedColumn<String>(
    'color',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _sortKeyMeta = const VerificationMeta(
    'sortKey',
  );
  @override
  late final GeneratedColumn<String> sortKey = GeneratedColumn<String>(
    'sort_key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _restrictedMeta = const VerificationMeta(
    'restricted',
  );
  @override
  late final GeneratedColumn<bool> restricted = GeneratedColumn<bool>(
    'restricted',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("restricted" IN (0, 1))',
    ),
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    channelId,
    name,
    color,
    sortKey,
    restricted,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'forum_tags';
  @override
  VerificationContext validateIntegrity(
    Insertable<ForumTagRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('name')) {
      context.handle(
        _nameMeta,
        name.isAcceptableOrUnknown(data['name']!, _nameMeta),
      );
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('color')) {
      context.handle(
        _colorMeta,
        color.isAcceptableOrUnknown(data['color']!, _colorMeta),
      );
    }
    if (data.containsKey('sort_key')) {
      context.handle(
        _sortKeyMeta,
        sortKey.isAcceptableOrUnknown(data['sort_key']!, _sortKeyMeta),
      );
    } else if (isInserting) {
      context.missing(_sortKeyMeta);
    }
    if (data.containsKey('restricted')) {
      context.handle(
        _restrictedMeta,
        restricted.isAcceptableOrUnknown(data['restricted']!, _restrictedMeta),
      );
    } else if (isInserting) {
      context.missing(_restrictedMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ForumTagRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ForumTagRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      name: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}name'],
      )!,
      color: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}color'],
      ),
      sortKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sort_key'],
      )!,
      restricted: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}restricted'],
      )!,
    );
  }

  @override
  $ForumTagsTable createAlias(String alias) {
    return $ForumTagsTable(attachedDatabase, alias);
  }
}

class ForumTagRow extends DataClass implements Insertable<ForumTagRow> {
  /// 03 `forum_tags.id`.
  final String id;

  /// 03 `forum_tags.channel_id`.
  final String channelId;

  /// 03 `forum_tags.name`.
  final String name;

  /// 03 `forum_tags.color`.
  final String? color;

  /// 03 `forum_tags.sort_key`.
  final String sortKey;

  /// 03 `forum_tags.restricted`.
  final bool restricted;
  const ForumTagRow({
    required this.id,
    required this.channelId,
    required this.name,
    this.color,
    required this.sortKey,
    required this.restricted,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['channel_id'] = Variable<String>(channelId);
    map['name'] = Variable<String>(name);
    if (!nullToAbsent || color != null) {
      map['color'] = Variable<String>(color);
    }
    map['sort_key'] = Variable<String>(sortKey);
    map['restricted'] = Variable<bool>(restricted);
    return map;
  }

  ForumTagsCompanion toCompanion(bool nullToAbsent) {
    return ForumTagsCompanion(
      id: Value(id),
      channelId: Value(channelId),
      name: Value(name),
      color: color == null && nullToAbsent
          ? const Value.absent()
          : Value(color),
      sortKey: Value(sortKey),
      restricted: Value(restricted),
    );
  }

  factory ForumTagRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ForumTagRow(
      id: serializer.fromJson<String>(json['id']),
      channelId: serializer.fromJson<String>(json['channelId']),
      name: serializer.fromJson<String>(json['name']),
      color: serializer.fromJson<String?>(json['color']),
      sortKey: serializer.fromJson<String>(json['sortKey']),
      restricted: serializer.fromJson<bool>(json['restricted']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'channelId': serializer.toJson<String>(channelId),
      'name': serializer.toJson<String>(name),
      'color': serializer.toJson<String?>(color),
      'sortKey': serializer.toJson<String>(sortKey),
      'restricted': serializer.toJson<bool>(restricted),
    };
  }

  ForumTagRow copyWith({
    String? id,
    String? channelId,
    String? name,
    Value<String?> color = const Value.absent(),
    String? sortKey,
    bool? restricted,
  }) => ForumTagRow(
    id: id ?? this.id,
    channelId: channelId ?? this.channelId,
    name: name ?? this.name,
    color: color.present ? color.value : this.color,
    sortKey: sortKey ?? this.sortKey,
    restricted: restricted ?? this.restricted,
  );
  ForumTagRow copyWithCompanion(ForumTagsCompanion data) {
    return ForumTagRow(
      id: data.id.present ? data.id.value : this.id,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      name: data.name.present ? data.name.value : this.name,
      color: data.color.present ? data.color.value : this.color,
      sortKey: data.sortKey.present ? data.sortKey.value : this.sortKey,
      restricted: data.restricted.present
          ? data.restricted.value
          : this.restricted,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ForumTagRow(')
          ..write('id: $id, ')
          ..write('channelId: $channelId, ')
          ..write('name: $name, ')
          ..write('color: $color, ')
          ..write('sortKey: $sortKey, ')
          ..write('restricted: $restricted')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(id, channelId, name, color, sortKey, restricted);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ForumTagRow &&
          other.id == this.id &&
          other.channelId == this.channelId &&
          other.name == this.name &&
          other.color == this.color &&
          other.sortKey == this.sortKey &&
          other.restricted == this.restricted);
}

class ForumTagsCompanion extends UpdateCompanion<ForumTagRow> {
  final Value<String> id;
  final Value<String> channelId;
  final Value<String> name;
  final Value<String?> color;
  final Value<String> sortKey;
  final Value<bool> restricted;
  final Value<int> rowid;
  const ForumTagsCompanion({
    this.id = const Value.absent(),
    this.channelId = const Value.absent(),
    this.name = const Value.absent(),
    this.color = const Value.absent(),
    this.sortKey = const Value.absent(),
    this.restricted = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ForumTagsCompanion.insert({
    required String id,
    required String channelId,
    required String name,
    this.color = const Value.absent(),
    required String sortKey,
    required bool restricted,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       channelId = Value(channelId),
       name = Value(name),
       sortKey = Value(sortKey),
       restricted = Value(restricted);
  static Insertable<ForumTagRow> custom({
    Expression<String>? id,
    Expression<String>? channelId,
    Expression<String>? name,
    Expression<String>? color,
    Expression<String>? sortKey,
    Expression<bool>? restricted,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (channelId != null) 'channel_id': channelId,
      if (name != null) 'name': name,
      if (color != null) 'color': color,
      if (sortKey != null) 'sort_key': sortKey,
      if (restricted != null) 'restricted': restricted,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ForumTagsCompanion copyWith({
    Value<String>? id,
    Value<String>? channelId,
    Value<String>? name,
    Value<String?>? color,
    Value<String>? sortKey,
    Value<bool>? restricted,
    Value<int>? rowid,
  }) {
    return ForumTagsCompanion(
      id: id ?? this.id,
      channelId: channelId ?? this.channelId,
      name: name ?? this.name,
      color: color ?? this.color,
      sortKey: sortKey ?? this.sortKey,
      restricted: restricted ?? this.restricted,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (color.present) {
      map['color'] = Variable<String>(color.value);
    }
    if (sortKey.present) {
      map['sort_key'] = Variable<String>(sortKey.value);
    }
    if (restricted.present) {
      map['restricted'] = Variable<bool>(restricted.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ForumTagsCompanion(')
          ..write('id: $id, ')
          ..write('channelId: $channelId, ')
          ..write('name: $name, ')
          ..write('color: $color, ')
          ..write('sortKey: $sortKey, ')
          ..write('restricted: $restricted, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ThreadsTable extends Threads with TableInfo<$ThreadsTable, ThreadRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ThreadsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _parentMessageIdMeta = const VerificationMeta(
    'parentMessageId',
  );
  @override
  late final GeneratedColumn<String> parentMessageId = GeneratedColumn<String>(
    'parent_message_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _titleMeta = const VerificationMeta('title');
  @override
  late final GeneratedColumn<String> title = GeneratedColumn<String>(
    'title',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _titleSourceMeta = const VerificationMeta(
    'titleSource',
  );
  @override
  late final GeneratedColumn<String> titleSource = GeneratedColumn<String>(
    'title_source',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateMeta = const VerificationMeta('state');
  @override
  late final GeneratedColumn<String> state = GeneratedColumn<String>(
    'state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _closedAtMeta = const VerificationMeta(
    'closedAt',
  );
  @override
  late final GeneratedColumn<DateTime> closedAt = GeneratedColumn<DateTime>(
    'closed_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _closedByMeta = const VerificationMeta(
    'closedBy',
  );
  @override
  late final GeneratedColumn<String> closedBy = GeneratedColumn<String>(
    'closed_by',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _operatorAgentIdMeta = const VerificationMeta(
    'operatorAgentId',
  );
  @override
  late final GeneratedColumn<String> operatorAgentId = GeneratedColumn<String>(
    'operator_agent_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _billingModeMeta = const VerificationMeta(
    'billingMode',
  );
  @override
  late final GeneratedColumn<String> billingMode = GeneratedColumn<String>(
    'billing_mode',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _lastMessageSeqMeta = const VerificationMeta(
    'lastMessageSeq',
  );
  @override
  late final GeneratedColumn<int> lastMessageSeq = GeneratedColumn<int>(
    'last_message_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _unreadFloorSeqMeta = const VerificationMeta(
    'unreadFloorSeq',
  );
  @override
  late final GeneratedColumn<int> unreadFloorSeq = GeneratedColumn<int>(
    'unread_floor_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _lastActivityAtMeta = const VerificationMeta(
    'lastActivityAt',
  );
  @override
  late final GeneratedColumn<DateTime> lastActivityAt =
      GeneratedColumn<DateTime>(
        'last_activity_at',
        aliasedName,
        false,
        type: DriftSqlType.dateTime,
        requiredDuringInsert: true,
      );
  static const VerificationMeta _messageCountMeta = const VerificationMeta(
    'messageCount',
  );
  @override
  late final GeneratedColumn<int> messageCount = GeneratedColumn<int>(
    'message_count',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdByMeta = const VerificationMeta(
    'createdBy',
  );
  @override
  late final GeneratedColumn<String> createdBy = GeneratedColumn<String>(
    'created_by',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _movedAtMeta = const VerificationMeta(
    'movedAt',
  );
  @override
  late final GeneratedColumn<DateTime> movedAt = GeneratedColumn<DateTime>(
    'moved_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _lastAccessedAtMeta = const VerificationMeta(
    'lastAccessedAt',
  );
  @override
  late final GeneratedColumn<int> lastAccessedAt = GeneratedColumn<int>(
    'last_accessed_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    channelId,
    kind,
    parentMessageId,
    title,
    titleSource,
    state,
    closedAt,
    closedBy,
    operatorAgentId,
    billingMode,
    lastMessageSeq,
    unreadFloorSeq,
    lastActivityAt,
    messageCount,
    createdBy,
    createdAt,
    movedAt,
    version,
    lastAccessedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'threads';
  @override
  VerificationContext validateIntegrity(
    Insertable<ThreadRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('parent_message_id')) {
      context.handle(
        _parentMessageIdMeta,
        parentMessageId.isAcceptableOrUnknown(
          data['parent_message_id']!,
          _parentMessageIdMeta,
        ),
      );
    }
    if (data.containsKey('title')) {
      context.handle(
        _titleMeta,
        title.isAcceptableOrUnknown(data['title']!, _titleMeta),
      );
    } else if (isInserting) {
      context.missing(_titleMeta);
    }
    if (data.containsKey('title_source')) {
      context.handle(
        _titleSourceMeta,
        titleSource.isAcceptableOrUnknown(
          data['title_source']!,
          _titleSourceMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_titleSourceMeta);
    }
    if (data.containsKey('state')) {
      context.handle(
        _stateMeta,
        state.isAcceptableOrUnknown(data['state']!, _stateMeta),
      );
    } else if (isInserting) {
      context.missing(_stateMeta);
    }
    if (data.containsKey('closed_at')) {
      context.handle(
        _closedAtMeta,
        closedAt.isAcceptableOrUnknown(data['closed_at']!, _closedAtMeta),
      );
    }
    if (data.containsKey('closed_by')) {
      context.handle(
        _closedByMeta,
        closedBy.isAcceptableOrUnknown(data['closed_by']!, _closedByMeta),
      );
    }
    if (data.containsKey('operator_agent_id')) {
      context.handle(
        _operatorAgentIdMeta,
        operatorAgentId.isAcceptableOrUnknown(
          data['operator_agent_id']!,
          _operatorAgentIdMeta,
        ),
      );
    }
    if (data.containsKey('billing_mode')) {
      context.handle(
        _billingModeMeta,
        billingMode.isAcceptableOrUnknown(
          data['billing_mode']!,
          _billingModeMeta,
        ),
      );
    }
    if (data.containsKey('last_message_seq')) {
      context.handle(
        _lastMessageSeqMeta,
        lastMessageSeq.isAcceptableOrUnknown(
          data['last_message_seq']!,
          _lastMessageSeqMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_lastMessageSeqMeta);
    }
    if (data.containsKey('unread_floor_seq')) {
      context.handle(
        _unreadFloorSeqMeta,
        unreadFloorSeq.isAcceptableOrUnknown(
          data['unread_floor_seq']!,
          _unreadFloorSeqMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_unreadFloorSeqMeta);
    }
    if (data.containsKey('last_activity_at')) {
      context.handle(
        _lastActivityAtMeta,
        lastActivityAt.isAcceptableOrUnknown(
          data['last_activity_at']!,
          _lastActivityAtMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_lastActivityAtMeta);
    }
    if (data.containsKey('message_count')) {
      context.handle(
        _messageCountMeta,
        messageCount.isAcceptableOrUnknown(
          data['message_count']!,
          _messageCountMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_messageCountMeta);
    }
    if (data.containsKey('created_by')) {
      context.handle(
        _createdByMeta,
        createdBy.isAcceptableOrUnknown(data['created_by']!, _createdByMeta),
      );
    } else if (isInserting) {
      context.missing(_createdByMeta);
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('moved_at')) {
      context.handle(
        _movedAtMeta,
        movedAt.isAcceptableOrUnknown(data['moved_at']!, _movedAtMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('last_accessed_at')) {
      context.handle(
        _lastAccessedAtMeta,
        lastAccessedAt.isAcceptableOrUnknown(
          data['last_accessed_at']!,
          _lastAccessedAtMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_lastAccessedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ThreadRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ThreadRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      parentMessageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}parent_message_id'],
      ),
      title: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}title'],
      )!,
      titleSource: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}title_source'],
      )!,
      state: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state'],
      )!,
      closedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}closed_at'],
      ),
      closedBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}closed_by'],
      ),
      operatorAgentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}operator_agent_id'],
      ),
      billingMode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}billing_mode'],
      ),
      lastMessageSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}last_message_seq'],
      )!,
      unreadFloorSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}unread_floor_seq'],
      )!,
      lastActivityAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}last_activity_at'],
      )!,
      messageCount: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}message_count'],
      )!,
      createdBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}created_by'],
      )!,
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      movedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}moved_at'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      lastAccessedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}last_accessed_at'],
      )!,
    );
  }

  @override
  $ThreadsTable createAlias(String alias) {
    return $ThreadsTable(attachedDatabase, alias);
  }
}

class ThreadRow extends DataClass implements Insertable<ThreadRow> {
  /// 03 `threads.id`.
  final String id;

  /// 03 `threads.channel_id`.
  final String channelId;

  /// 03 `threads.kind`.
  final String kind;

  /// 03 `threads.parent_message_id`.
  final String? parentMessageId;

  /// 03 `threads.title`.
  final String title;

  /// 03 `threads.title_source`.
  final String titleSource;

  /// 03 `threads.state`.
  final String state;

  /// 03 `threads.closed_at`.
  final DateTime? closedAt;

  /// 03 `threads.closed_by`.
  final String? closedBy;

  /// 03 `threads.operator_agent_id`.
  final String? operatorAgentId;

  /// API `Thread.billing_mode` of the operator.
  final String? billingMode;

  /// 03 `threads.last_message_seq`.
  final int lastMessageSeq;

  /// 03 `threads.unread_floor_seq`.
  final int unreadFloorSeq;

  /// 03 `threads.last_activity_at`.
  final DateTime lastActivityAt;

  /// 03 `threads.message_count`.
  final int messageCount;

  /// 03 `threads.created_by`.
  final String createdBy;

  /// 03 `threads.created_at`.
  final DateTime createdAt;

  /// 03 `threads.moved_at`.
  final DateTime? movedAt;

  /// 03 `threads.version`.
  final int version;

  /// Local: last time the person opened the thread, milliseconds since the epoch (15 6.3).
  final int lastAccessedAt;
  const ThreadRow({
    required this.id,
    required this.channelId,
    required this.kind,
    this.parentMessageId,
    required this.title,
    required this.titleSource,
    required this.state,
    this.closedAt,
    this.closedBy,
    this.operatorAgentId,
    this.billingMode,
    required this.lastMessageSeq,
    required this.unreadFloorSeq,
    required this.lastActivityAt,
    required this.messageCount,
    required this.createdBy,
    required this.createdAt,
    this.movedAt,
    required this.version,
    required this.lastAccessedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['channel_id'] = Variable<String>(channelId);
    map['kind'] = Variable<String>(kind);
    if (!nullToAbsent || parentMessageId != null) {
      map['parent_message_id'] = Variable<String>(parentMessageId);
    }
    map['title'] = Variable<String>(title);
    map['title_source'] = Variable<String>(titleSource);
    map['state'] = Variable<String>(state);
    if (!nullToAbsent || closedAt != null) {
      map['closed_at'] = Variable<DateTime>(closedAt);
    }
    if (!nullToAbsent || closedBy != null) {
      map['closed_by'] = Variable<String>(closedBy);
    }
    if (!nullToAbsent || operatorAgentId != null) {
      map['operator_agent_id'] = Variable<String>(operatorAgentId);
    }
    if (!nullToAbsent || billingMode != null) {
      map['billing_mode'] = Variable<String>(billingMode);
    }
    map['last_message_seq'] = Variable<int>(lastMessageSeq);
    map['unread_floor_seq'] = Variable<int>(unreadFloorSeq);
    map['last_activity_at'] = Variable<DateTime>(lastActivityAt);
    map['message_count'] = Variable<int>(messageCount);
    map['created_by'] = Variable<String>(createdBy);
    map['created_at'] = Variable<DateTime>(createdAt);
    if (!nullToAbsent || movedAt != null) {
      map['moved_at'] = Variable<DateTime>(movedAt);
    }
    map['version'] = Variable<int>(version);
    map['last_accessed_at'] = Variable<int>(lastAccessedAt);
    return map;
  }

  ThreadsCompanion toCompanion(bool nullToAbsent) {
    return ThreadsCompanion(
      id: Value(id),
      channelId: Value(channelId),
      kind: Value(kind),
      parentMessageId: parentMessageId == null && nullToAbsent
          ? const Value.absent()
          : Value(parentMessageId),
      title: Value(title),
      titleSource: Value(titleSource),
      state: Value(state),
      closedAt: closedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(closedAt),
      closedBy: closedBy == null && nullToAbsent
          ? const Value.absent()
          : Value(closedBy),
      operatorAgentId: operatorAgentId == null && nullToAbsent
          ? const Value.absent()
          : Value(operatorAgentId),
      billingMode: billingMode == null && nullToAbsent
          ? const Value.absent()
          : Value(billingMode),
      lastMessageSeq: Value(lastMessageSeq),
      unreadFloorSeq: Value(unreadFloorSeq),
      lastActivityAt: Value(lastActivityAt),
      messageCount: Value(messageCount),
      createdBy: Value(createdBy),
      createdAt: Value(createdAt),
      movedAt: movedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(movedAt),
      version: Value(version),
      lastAccessedAt: Value(lastAccessedAt),
    );
  }

  factory ThreadRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ThreadRow(
      id: serializer.fromJson<String>(json['id']),
      channelId: serializer.fromJson<String>(json['channelId']),
      kind: serializer.fromJson<String>(json['kind']),
      parentMessageId: serializer.fromJson<String?>(json['parentMessageId']),
      title: serializer.fromJson<String>(json['title']),
      titleSource: serializer.fromJson<String>(json['titleSource']),
      state: serializer.fromJson<String>(json['state']),
      closedAt: serializer.fromJson<DateTime?>(json['closedAt']),
      closedBy: serializer.fromJson<String?>(json['closedBy']),
      operatorAgentId: serializer.fromJson<String?>(json['operatorAgentId']),
      billingMode: serializer.fromJson<String?>(json['billingMode']),
      lastMessageSeq: serializer.fromJson<int>(json['lastMessageSeq']),
      unreadFloorSeq: serializer.fromJson<int>(json['unreadFloorSeq']),
      lastActivityAt: serializer.fromJson<DateTime>(json['lastActivityAt']),
      messageCount: serializer.fromJson<int>(json['messageCount']),
      createdBy: serializer.fromJson<String>(json['createdBy']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      movedAt: serializer.fromJson<DateTime?>(json['movedAt']),
      version: serializer.fromJson<int>(json['version']),
      lastAccessedAt: serializer.fromJson<int>(json['lastAccessedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'channelId': serializer.toJson<String>(channelId),
      'kind': serializer.toJson<String>(kind),
      'parentMessageId': serializer.toJson<String?>(parentMessageId),
      'title': serializer.toJson<String>(title),
      'titleSource': serializer.toJson<String>(titleSource),
      'state': serializer.toJson<String>(state),
      'closedAt': serializer.toJson<DateTime?>(closedAt),
      'closedBy': serializer.toJson<String?>(closedBy),
      'operatorAgentId': serializer.toJson<String?>(operatorAgentId),
      'billingMode': serializer.toJson<String?>(billingMode),
      'lastMessageSeq': serializer.toJson<int>(lastMessageSeq),
      'unreadFloorSeq': serializer.toJson<int>(unreadFloorSeq),
      'lastActivityAt': serializer.toJson<DateTime>(lastActivityAt),
      'messageCount': serializer.toJson<int>(messageCount),
      'createdBy': serializer.toJson<String>(createdBy),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'movedAt': serializer.toJson<DateTime?>(movedAt),
      'version': serializer.toJson<int>(version),
      'lastAccessedAt': serializer.toJson<int>(lastAccessedAt),
    };
  }

  ThreadRow copyWith({
    String? id,
    String? channelId,
    String? kind,
    Value<String?> parentMessageId = const Value.absent(),
    String? title,
    String? titleSource,
    String? state,
    Value<DateTime?> closedAt = const Value.absent(),
    Value<String?> closedBy = const Value.absent(),
    Value<String?> operatorAgentId = const Value.absent(),
    Value<String?> billingMode = const Value.absent(),
    int? lastMessageSeq,
    int? unreadFloorSeq,
    DateTime? lastActivityAt,
    int? messageCount,
    String? createdBy,
    DateTime? createdAt,
    Value<DateTime?> movedAt = const Value.absent(),
    int? version,
    int? lastAccessedAt,
  }) => ThreadRow(
    id: id ?? this.id,
    channelId: channelId ?? this.channelId,
    kind: kind ?? this.kind,
    parentMessageId: parentMessageId.present
        ? parentMessageId.value
        : this.parentMessageId,
    title: title ?? this.title,
    titleSource: titleSource ?? this.titleSource,
    state: state ?? this.state,
    closedAt: closedAt.present ? closedAt.value : this.closedAt,
    closedBy: closedBy.present ? closedBy.value : this.closedBy,
    operatorAgentId: operatorAgentId.present
        ? operatorAgentId.value
        : this.operatorAgentId,
    billingMode: billingMode.present ? billingMode.value : this.billingMode,
    lastMessageSeq: lastMessageSeq ?? this.lastMessageSeq,
    unreadFloorSeq: unreadFloorSeq ?? this.unreadFloorSeq,
    lastActivityAt: lastActivityAt ?? this.lastActivityAt,
    messageCount: messageCount ?? this.messageCount,
    createdBy: createdBy ?? this.createdBy,
    createdAt: createdAt ?? this.createdAt,
    movedAt: movedAt.present ? movedAt.value : this.movedAt,
    version: version ?? this.version,
    lastAccessedAt: lastAccessedAt ?? this.lastAccessedAt,
  );
  ThreadRow copyWithCompanion(ThreadsCompanion data) {
    return ThreadRow(
      id: data.id.present ? data.id.value : this.id,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      kind: data.kind.present ? data.kind.value : this.kind,
      parentMessageId: data.parentMessageId.present
          ? data.parentMessageId.value
          : this.parentMessageId,
      title: data.title.present ? data.title.value : this.title,
      titleSource: data.titleSource.present
          ? data.titleSource.value
          : this.titleSource,
      state: data.state.present ? data.state.value : this.state,
      closedAt: data.closedAt.present ? data.closedAt.value : this.closedAt,
      closedBy: data.closedBy.present ? data.closedBy.value : this.closedBy,
      operatorAgentId: data.operatorAgentId.present
          ? data.operatorAgentId.value
          : this.operatorAgentId,
      billingMode: data.billingMode.present
          ? data.billingMode.value
          : this.billingMode,
      lastMessageSeq: data.lastMessageSeq.present
          ? data.lastMessageSeq.value
          : this.lastMessageSeq,
      unreadFloorSeq: data.unreadFloorSeq.present
          ? data.unreadFloorSeq.value
          : this.unreadFloorSeq,
      lastActivityAt: data.lastActivityAt.present
          ? data.lastActivityAt.value
          : this.lastActivityAt,
      messageCount: data.messageCount.present
          ? data.messageCount.value
          : this.messageCount,
      createdBy: data.createdBy.present ? data.createdBy.value : this.createdBy,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      movedAt: data.movedAt.present ? data.movedAt.value : this.movedAt,
      version: data.version.present ? data.version.value : this.version,
      lastAccessedAt: data.lastAccessedAt.present
          ? data.lastAccessedAt.value
          : this.lastAccessedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ThreadRow(')
          ..write('id: $id, ')
          ..write('channelId: $channelId, ')
          ..write('kind: $kind, ')
          ..write('parentMessageId: $parentMessageId, ')
          ..write('title: $title, ')
          ..write('titleSource: $titleSource, ')
          ..write('state: $state, ')
          ..write('closedAt: $closedAt, ')
          ..write('closedBy: $closedBy, ')
          ..write('operatorAgentId: $operatorAgentId, ')
          ..write('billingMode: $billingMode, ')
          ..write('lastMessageSeq: $lastMessageSeq, ')
          ..write('unreadFloorSeq: $unreadFloorSeq, ')
          ..write('lastActivityAt: $lastActivityAt, ')
          ..write('messageCount: $messageCount, ')
          ..write('createdBy: $createdBy, ')
          ..write('createdAt: $createdAt, ')
          ..write('movedAt: $movedAt, ')
          ..write('version: $version, ')
          ..write('lastAccessedAt: $lastAccessedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    channelId,
    kind,
    parentMessageId,
    title,
    titleSource,
    state,
    closedAt,
    closedBy,
    operatorAgentId,
    billingMode,
    lastMessageSeq,
    unreadFloorSeq,
    lastActivityAt,
    messageCount,
    createdBy,
    createdAt,
    movedAt,
    version,
    lastAccessedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ThreadRow &&
          other.id == this.id &&
          other.channelId == this.channelId &&
          other.kind == this.kind &&
          other.parentMessageId == this.parentMessageId &&
          other.title == this.title &&
          other.titleSource == this.titleSource &&
          other.state == this.state &&
          other.closedAt == this.closedAt &&
          other.closedBy == this.closedBy &&
          other.operatorAgentId == this.operatorAgentId &&
          other.billingMode == this.billingMode &&
          other.lastMessageSeq == this.lastMessageSeq &&
          other.unreadFloorSeq == this.unreadFloorSeq &&
          other.lastActivityAt == this.lastActivityAt &&
          other.messageCount == this.messageCount &&
          other.createdBy == this.createdBy &&
          other.createdAt == this.createdAt &&
          other.movedAt == this.movedAt &&
          other.version == this.version &&
          other.lastAccessedAt == this.lastAccessedAt);
}

class ThreadsCompanion extends UpdateCompanion<ThreadRow> {
  final Value<String> id;
  final Value<String> channelId;
  final Value<String> kind;
  final Value<String?> parentMessageId;
  final Value<String> title;
  final Value<String> titleSource;
  final Value<String> state;
  final Value<DateTime?> closedAt;
  final Value<String?> closedBy;
  final Value<String?> operatorAgentId;
  final Value<String?> billingMode;
  final Value<int> lastMessageSeq;
  final Value<int> unreadFloorSeq;
  final Value<DateTime> lastActivityAt;
  final Value<int> messageCount;
  final Value<String> createdBy;
  final Value<DateTime> createdAt;
  final Value<DateTime?> movedAt;
  final Value<int> version;
  final Value<int> lastAccessedAt;
  final Value<int> rowid;
  const ThreadsCompanion({
    this.id = const Value.absent(),
    this.channelId = const Value.absent(),
    this.kind = const Value.absent(),
    this.parentMessageId = const Value.absent(),
    this.title = const Value.absent(),
    this.titleSource = const Value.absent(),
    this.state = const Value.absent(),
    this.closedAt = const Value.absent(),
    this.closedBy = const Value.absent(),
    this.operatorAgentId = const Value.absent(),
    this.billingMode = const Value.absent(),
    this.lastMessageSeq = const Value.absent(),
    this.unreadFloorSeq = const Value.absent(),
    this.lastActivityAt = const Value.absent(),
    this.messageCount = const Value.absent(),
    this.createdBy = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.movedAt = const Value.absent(),
    this.version = const Value.absent(),
    this.lastAccessedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ThreadsCompanion.insert({
    required String id,
    required String channelId,
    required String kind,
    this.parentMessageId = const Value.absent(),
    required String title,
    required String titleSource,
    required String state,
    this.closedAt = const Value.absent(),
    this.closedBy = const Value.absent(),
    this.operatorAgentId = const Value.absent(),
    this.billingMode = const Value.absent(),
    required int lastMessageSeq,
    required int unreadFloorSeq,
    required DateTime lastActivityAt,
    required int messageCount,
    required String createdBy,
    required DateTime createdAt,
    this.movedAt = const Value.absent(),
    required int version,
    required int lastAccessedAt,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       channelId = Value(channelId),
       kind = Value(kind),
       title = Value(title),
       titleSource = Value(titleSource),
       state = Value(state),
       lastMessageSeq = Value(lastMessageSeq),
       unreadFloorSeq = Value(unreadFloorSeq),
       lastActivityAt = Value(lastActivityAt),
       messageCount = Value(messageCount),
       createdBy = Value(createdBy),
       createdAt = Value(createdAt),
       version = Value(version),
       lastAccessedAt = Value(lastAccessedAt);
  static Insertable<ThreadRow> custom({
    Expression<String>? id,
    Expression<String>? channelId,
    Expression<String>? kind,
    Expression<String>? parentMessageId,
    Expression<String>? title,
    Expression<String>? titleSource,
    Expression<String>? state,
    Expression<DateTime>? closedAt,
    Expression<String>? closedBy,
    Expression<String>? operatorAgentId,
    Expression<String>? billingMode,
    Expression<int>? lastMessageSeq,
    Expression<int>? unreadFloorSeq,
    Expression<DateTime>? lastActivityAt,
    Expression<int>? messageCount,
    Expression<String>? createdBy,
    Expression<DateTime>? createdAt,
    Expression<DateTime>? movedAt,
    Expression<int>? version,
    Expression<int>? lastAccessedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (channelId != null) 'channel_id': channelId,
      if (kind != null) 'kind': kind,
      if (parentMessageId != null) 'parent_message_id': parentMessageId,
      if (title != null) 'title': title,
      if (titleSource != null) 'title_source': titleSource,
      if (state != null) 'state': state,
      if (closedAt != null) 'closed_at': closedAt,
      if (closedBy != null) 'closed_by': closedBy,
      if (operatorAgentId != null) 'operator_agent_id': operatorAgentId,
      if (billingMode != null) 'billing_mode': billingMode,
      if (lastMessageSeq != null) 'last_message_seq': lastMessageSeq,
      if (unreadFloorSeq != null) 'unread_floor_seq': unreadFloorSeq,
      if (lastActivityAt != null) 'last_activity_at': lastActivityAt,
      if (messageCount != null) 'message_count': messageCount,
      if (createdBy != null) 'created_by': createdBy,
      if (createdAt != null) 'created_at': createdAt,
      if (movedAt != null) 'moved_at': movedAt,
      if (version != null) 'version': version,
      if (lastAccessedAt != null) 'last_accessed_at': lastAccessedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ThreadsCompanion copyWith({
    Value<String>? id,
    Value<String>? channelId,
    Value<String>? kind,
    Value<String?>? parentMessageId,
    Value<String>? title,
    Value<String>? titleSource,
    Value<String>? state,
    Value<DateTime?>? closedAt,
    Value<String?>? closedBy,
    Value<String?>? operatorAgentId,
    Value<String?>? billingMode,
    Value<int>? lastMessageSeq,
    Value<int>? unreadFloorSeq,
    Value<DateTime>? lastActivityAt,
    Value<int>? messageCount,
    Value<String>? createdBy,
    Value<DateTime>? createdAt,
    Value<DateTime?>? movedAt,
    Value<int>? version,
    Value<int>? lastAccessedAt,
    Value<int>? rowid,
  }) {
    return ThreadsCompanion(
      id: id ?? this.id,
      channelId: channelId ?? this.channelId,
      kind: kind ?? this.kind,
      parentMessageId: parentMessageId ?? this.parentMessageId,
      title: title ?? this.title,
      titleSource: titleSource ?? this.titleSource,
      state: state ?? this.state,
      closedAt: closedAt ?? this.closedAt,
      closedBy: closedBy ?? this.closedBy,
      operatorAgentId: operatorAgentId ?? this.operatorAgentId,
      billingMode: billingMode ?? this.billingMode,
      lastMessageSeq: lastMessageSeq ?? this.lastMessageSeq,
      unreadFloorSeq: unreadFloorSeq ?? this.unreadFloorSeq,
      lastActivityAt: lastActivityAt ?? this.lastActivityAt,
      messageCount: messageCount ?? this.messageCount,
      createdBy: createdBy ?? this.createdBy,
      createdAt: createdAt ?? this.createdAt,
      movedAt: movedAt ?? this.movedAt,
      version: version ?? this.version,
      lastAccessedAt: lastAccessedAt ?? this.lastAccessedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (parentMessageId.present) {
      map['parent_message_id'] = Variable<String>(parentMessageId.value);
    }
    if (title.present) {
      map['title'] = Variable<String>(title.value);
    }
    if (titleSource.present) {
      map['title_source'] = Variable<String>(titleSource.value);
    }
    if (state.present) {
      map['state'] = Variable<String>(state.value);
    }
    if (closedAt.present) {
      map['closed_at'] = Variable<DateTime>(closedAt.value);
    }
    if (closedBy.present) {
      map['closed_by'] = Variable<String>(closedBy.value);
    }
    if (operatorAgentId.present) {
      map['operator_agent_id'] = Variable<String>(operatorAgentId.value);
    }
    if (billingMode.present) {
      map['billing_mode'] = Variable<String>(billingMode.value);
    }
    if (lastMessageSeq.present) {
      map['last_message_seq'] = Variable<int>(lastMessageSeq.value);
    }
    if (unreadFloorSeq.present) {
      map['unread_floor_seq'] = Variable<int>(unreadFloorSeq.value);
    }
    if (lastActivityAt.present) {
      map['last_activity_at'] = Variable<DateTime>(lastActivityAt.value);
    }
    if (messageCount.present) {
      map['message_count'] = Variable<int>(messageCount.value);
    }
    if (createdBy.present) {
      map['created_by'] = Variable<String>(createdBy.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (movedAt.present) {
      map['moved_at'] = Variable<DateTime>(movedAt.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (lastAccessedAt.present) {
      map['last_accessed_at'] = Variable<int>(lastAccessedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ThreadsCompanion(')
          ..write('id: $id, ')
          ..write('channelId: $channelId, ')
          ..write('kind: $kind, ')
          ..write('parentMessageId: $parentMessageId, ')
          ..write('title: $title, ')
          ..write('titleSource: $titleSource, ')
          ..write('state: $state, ')
          ..write('closedAt: $closedAt, ')
          ..write('closedBy: $closedBy, ')
          ..write('operatorAgentId: $operatorAgentId, ')
          ..write('billingMode: $billingMode, ')
          ..write('lastMessageSeq: $lastMessageSeq, ')
          ..write('unreadFloorSeq: $unreadFloorSeq, ')
          ..write('lastActivityAt: $lastActivityAt, ')
          ..write('messageCount: $messageCount, ')
          ..write('createdBy: $createdBy, ')
          ..write('createdAt: $createdAt, ')
          ..write('movedAt: $movedAt, ')
          ..write('version: $version, ')
          ..write('lastAccessedAt: $lastAccessedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ThreadTagsTable extends ThreadTags
    with TableInfo<$ThreadTagsTable, ThreadTagRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ThreadTagsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _tagIdMeta = const VerificationMeta('tagId');
  @override
  late final GeneratedColumn<String> tagId = GeneratedColumn<String>(
    'tag_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [threadId, tagId];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'thread_tags';
  @override
  VerificationContext validateIntegrity(
    Insertable<ThreadTagRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('tag_id')) {
      context.handle(
        _tagIdMeta,
        tagId.isAcceptableOrUnknown(data['tag_id']!, _tagIdMeta),
      );
    } else if (isInserting) {
      context.missing(_tagIdMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {threadId, tagId};
  @override
  ThreadTagRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ThreadTagRow(
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      tagId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}tag_id'],
      )!,
    );
  }

  @override
  $ThreadTagsTable createAlias(String alias) {
    return $ThreadTagsTable(attachedDatabase, alias);
  }
}

class ThreadTagRow extends DataClass implements Insertable<ThreadTagRow> {
  /// 03 `thread_tags.thread_id`.
  final String threadId;

  /// 03 `thread_tags.tag_id`.
  final String tagId;
  const ThreadTagRow({required this.threadId, required this.tagId});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['thread_id'] = Variable<String>(threadId);
    map['tag_id'] = Variable<String>(tagId);
    return map;
  }

  ThreadTagsCompanion toCompanion(bool nullToAbsent) {
    return ThreadTagsCompanion(threadId: Value(threadId), tagId: Value(tagId));
  }

  factory ThreadTagRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ThreadTagRow(
      threadId: serializer.fromJson<String>(json['threadId']),
      tagId: serializer.fromJson<String>(json['tagId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'threadId': serializer.toJson<String>(threadId),
      'tagId': serializer.toJson<String>(tagId),
    };
  }

  ThreadTagRow copyWith({String? threadId, String? tagId}) => ThreadTagRow(
    threadId: threadId ?? this.threadId,
    tagId: tagId ?? this.tagId,
  );
  ThreadTagRow copyWithCompanion(ThreadTagsCompanion data) {
    return ThreadTagRow(
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      tagId: data.tagId.present ? data.tagId.value : this.tagId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ThreadTagRow(')
          ..write('threadId: $threadId, ')
          ..write('tagId: $tagId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(threadId, tagId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ThreadTagRow &&
          other.threadId == this.threadId &&
          other.tagId == this.tagId);
}

class ThreadTagsCompanion extends UpdateCompanion<ThreadTagRow> {
  final Value<String> threadId;
  final Value<String> tagId;
  final Value<int> rowid;
  const ThreadTagsCompanion({
    this.threadId = const Value.absent(),
    this.tagId = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ThreadTagsCompanion.insert({
    required String threadId,
    required String tagId,
    this.rowid = const Value.absent(),
  }) : threadId = Value(threadId),
       tagId = Value(tagId);
  static Insertable<ThreadTagRow> custom({
    Expression<String>? threadId,
    Expression<String>? tagId,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (threadId != null) 'thread_id': threadId,
      if (tagId != null) 'tag_id': tagId,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ThreadTagsCompanion copyWith({
    Value<String>? threadId,
    Value<String>? tagId,
    Value<int>? rowid,
  }) {
    return ThreadTagsCompanion(
      threadId: threadId ?? this.threadId,
      tagId: tagId ?? this.tagId,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (tagId.present) {
      map['tag_id'] = Variable<String>(tagId.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ThreadTagsCompanion(')
          ..write('threadId: $threadId, ')
          ..write('tagId: $tagId, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $MessagesTable extends Messages
    with TableInfo<$MessagesTable, MessageRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $MessagesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadSeqMeta = const VerificationMeta(
    'threadSeq',
  );
  @override
  late final GeneratedColumn<int> threadSeq = GeneratedColumn<int>(
    'thread_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _authorPrincipalIdMeta = const VerificationMeta(
    'authorPrincipalId',
  );
  @override
  late final GeneratedColumn<String> authorPrincipalId =
      GeneratedColumn<String>(
        'author_principal_id',
        aliasedName,
        false,
        type: DriftSqlType.string,
        requiredDuringInsert: true,
      );
  static const VerificationMeta _clientMsgIdMeta = const VerificationMeta(
    'clientMsgId',
  );
  @override
  late final GeneratedColumn<String> clientMsgId = GeneratedColumn<String>(
    'client_msg_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _originMeta = const VerificationMeta('origin');
  @override
  late final GeneratedColumn<String> origin = GeneratedColumn<String>(
    'origin',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _systemCodeMeta = const VerificationMeta(
    'systemCode',
  );
  @override
  late final GeneratedColumn<String> systemCode = GeneratedColumn<String>(
    'system_code',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _contentMdMeta = const VerificationMeta(
    'contentMd',
  );
  @override
  late final GeneratedColumn<String> contentMd = GeneratedColumn<String>(
    'content_md',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _contentFormatMeta = const VerificationMeta(
    'contentFormat',
  );
  @override
  late final GeneratedColumn<int> contentFormat = GeneratedColumn<int>(
    'content_format',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _contentTruncatedMeta = const VerificationMeta(
    'contentTruncated',
  );
  @override
  late final GeneratedColumn<bool> contentTruncated = GeneratedColumn<bool>(
    'content_truncated',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("content_truncated" IN (0, 1))',
    ),
  );
  static const VerificationMeta _replyToMessageIdMeta = const VerificationMeta(
    'replyToMessageId',
  );
  @override
  late final GeneratedColumn<String> replyToMessageId = GeneratedColumn<String>(
    'reply_to_message_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _runIdMeta = const VerificationMeta('runId');
  @override
  late final GeneratedColumn<String> runId = GeneratedColumn<String>(
    'run_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _triggerStateMeta = const VerificationMeta(
    'triggerState',
  );
  @override
  late final GeneratedColumn<String> triggerState = GeneratedColumn<String>(
    'trigger_state',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _triggerStateReasonMeta =
      const VerificationMeta('triggerStateReason');
  @override
  late final GeneratedColumn<String> triggerStateReason =
      GeneratedColumn<String>(
        'trigger_state_reason',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _triggerStateAtMeta = const VerificationMeta(
    'triggerStateAt',
  );
  @override
  late final GeneratedColumn<DateTime> triggerStateAt =
      GeneratedColumn<DateTime>(
        'trigger_state_at',
        aliasedName,
        true,
        type: DriftSqlType.dateTime,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _silentMeta = const VerificationMeta('silent');
  @override
  late final GeneratedColumn<bool> silent = GeneratedColumn<bool>(
    'silent',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("silent" IN (0, 1))',
    ),
  );
  static const VerificationMeta _mentionIdsMeta = const VerificationMeta(
    'mentionIds',
  );
  @override
  late final GeneratedColumn<String> mentionIds = GeneratedColumn<String>(
    'mention_ids',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _pinnedMeta = const VerificationMeta('pinned');
  @override
  late final GeneratedColumn<bool> pinned = GeneratedColumn<bool>(
    'pinned',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("pinned" IN (0, 1))',
    ),
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _editedAtMeta = const VerificationMeta(
    'editedAt',
  );
  @override
  late final GeneratedColumn<DateTime> editedAt = GeneratedColumn<DateTime>(
    'edited_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _deletedAtMeta = const VerificationMeta(
    'deletedAt',
  );
  @override
  late final GeneratedColumn<DateTime> deletedAt = GeneratedColumn<DateTime>(
    'deleted_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _teamHandleMeta = const VerificationMeta(
    'teamHandle',
  );
  @override
  late final GeneratedColumn<String> teamHandle = GeneratedColumn<String>(
    'team_handle',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    threadId,
    channelId,
    threadSeq,
    authorPrincipalId,
    clientMsgId,
    origin,
    kind,
    systemCode,
    contentMd,
    contentFormat,
    contentTruncated,
    replyToMessageId,
    runId,
    triggerState,
    triggerStateReason,
    triggerStateAt,
    silent,
    mentionIds,
    pinned,
    version,
    editedAt,
    deletedAt,
    createdAt,
    teamHandle,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'messages';
  @override
  VerificationContext validateIntegrity(
    Insertable<MessageRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('thread_seq')) {
      context.handle(
        _threadSeqMeta,
        threadSeq.isAcceptableOrUnknown(data['thread_seq']!, _threadSeqMeta),
      );
    } else if (isInserting) {
      context.missing(_threadSeqMeta);
    }
    if (data.containsKey('author_principal_id')) {
      context.handle(
        _authorPrincipalIdMeta,
        authorPrincipalId.isAcceptableOrUnknown(
          data['author_principal_id']!,
          _authorPrincipalIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_authorPrincipalIdMeta);
    }
    if (data.containsKey('client_msg_id')) {
      context.handle(
        _clientMsgIdMeta,
        clientMsgId.isAcceptableOrUnknown(
          data['client_msg_id']!,
          _clientMsgIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_clientMsgIdMeta);
    }
    if (data.containsKey('origin')) {
      context.handle(
        _originMeta,
        origin.isAcceptableOrUnknown(data['origin']!, _originMeta),
      );
    } else if (isInserting) {
      context.missing(_originMeta);
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('system_code')) {
      context.handle(
        _systemCodeMeta,
        systemCode.isAcceptableOrUnknown(data['system_code']!, _systemCodeMeta),
      );
    }
    if (data.containsKey('content_md')) {
      context.handle(
        _contentMdMeta,
        contentMd.isAcceptableOrUnknown(data['content_md']!, _contentMdMeta),
      );
    } else if (isInserting) {
      context.missing(_contentMdMeta);
    }
    if (data.containsKey('content_format')) {
      context.handle(
        _contentFormatMeta,
        contentFormat.isAcceptableOrUnknown(
          data['content_format']!,
          _contentFormatMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_contentFormatMeta);
    }
    if (data.containsKey('content_truncated')) {
      context.handle(
        _contentTruncatedMeta,
        contentTruncated.isAcceptableOrUnknown(
          data['content_truncated']!,
          _contentTruncatedMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_contentTruncatedMeta);
    }
    if (data.containsKey('reply_to_message_id')) {
      context.handle(
        _replyToMessageIdMeta,
        replyToMessageId.isAcceptableOrUnknown(
          data['reply_to_message_id']!,
          _replyToMessageIdMeta,
        ),
      );
    }
    if (data.containsKey('run_id')) {
      context.handle(
        _runIdMeta,
        runId.isAcceptableOrUnknown(data['run_id']!, _runIdMeta),
      );
    }
    if (data.containsKey('trigger_state')) {
      context.handle(
        _triggerStateMeta,
        triggerState.isAcceptableOrUnknown(
          data['trigger_state']!,
          _triggerStateMeta,
        ),
      );
    }
    if (data.containsKey('trigger_state_reason')) {
      context.handle(
        _triggerStateReasonMeta,
        triggerStateReason.isAcceptableOrUnknown(
          data['trigger_state_reason']!,
          _triggerStateReasonMeta,
        ),
      );
    }
    if (data.containsKey('trigger_state_at')) {
      context.handle(
        _triggerStateAtMeta,
        triggerStateAt.isAcceptableOrUnknown(
          data['trigger_state_at']!,
          _triggerStateAtMeta,
        ),
      );
    }
    if (data.containsKey('silent')) {
      context.handle(
        _silentMeta,
        silent.isAcceptableOrUnknown(data['silent']!, _silentMeta),
      );
    } else if (isInserting) {
      context.missing(_silentMeta);
    }
    if (data.containsKey('mention_ids')) {
      context.handle(
        _mentionIdsMeta,
        mentionIds.isAcceptableOrUnknown(data['mention_ids']!, _mentionIdsMeta),
      );
    } else if (isInserting) {
      context.missing(_mentionIdsMeta);
    }
    if (data.containsKey('pinned')) {
      context.handle(
        _pinnedMeta,
        pinned.isAcceptableOrUnknown(data['pinned']!, _pinnedMeta),
      );
    } else if (isInserting) {
      context.missing(_pinnedMeta);
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('edited_at')) {
      context.handle(
        _editedAtMeta,
        editedAt.isAcceptableOrUnknown(data['edited_at']!, _editedAtMeta),
      );
    }
    if (data.containsKey('deleted_at')) {
      context.handle(
        _deletedAtMeta,
        deletedAt.isAcceptableOrUnknown(data['deleted_at']!, _deletedAtMeta),
      );
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('team_handle')) {
      context.handle(
        _teamHandleMeta,
        teamHandle.isAcceptableOrUnknown(data['team_handle']!, _teamHandleMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  MessageRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return MessageRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      threadSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}thread_seq'],
      )!,
      authorPrincipalId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}author_principal_id'],
      )!,
      clientMsgId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}client_msg_id'],
      )!,
      origin: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}origin'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      systemCode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}system_code'],
      ),
      contentMd: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}content_md'],
      )!,
      contentFormat: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}content_format'],
      )!,
      contentTruncated: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}content_truncated'],
      )!,
      replyToMessageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reply_to_message_id'],
      ),
      runId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}run_id'],
      ),
      triggerState: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}trigger_state'],
      ),
      triggerStateReason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}trigger_state_reason'],
      ),
      triggerStateAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}trigger_state_at'],
      ),
      silent: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}silent'],
      )!,
      mentionIds: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}mention_ids'],
      )!,
      pinned: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}pinned'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      editedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}edited_at'],
      ),
      deletedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}deleted_at'],
      ),
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      teamHandle: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}team_handle'],
      ),
    );
  }

  @override
  $MessagesTable createAlias(String alias) {
    return $MessagesTable(attachedDatabase, alias);
  }
}

class MessageRow extends DataClass implements Insertable<MessageRow> {
  /// 03 `messages.id`.
  final String id;

  /// 03 `messages.thread_id`.
  final String threadId;

  /// 03 `messages.channel_id`.
  final String channelId;

  /// 03 `messages.thread_seq`.
  final int threadSeq;

  /// 03 `messages.author_principal_id`.
  final String authorPrincipalId;

  /// 03 `messages.client_msg_id`.
  final String clientMsgId;

  /// 03 `messages.origin`.
  final String origin;

  /// 03 `messages.kind`.
  final String kind;

  /// 03 `messages.system_code`.
  final String? systemCode;

  /// 03 `messages.content_md`; empty for a tombstone.
  final String contentMd;

  /// 03 `messages.content_format`.
  final int contentFormat;

  /// API `Message.content_truncated` (04 2.2).
  final bool contentTruncated;

  /// 03 `messages.reply_to_message_id`.
  final String? replyToMessageId;

  /// 03 `messages.run_id`.
  final String? runId;

  /// 03 `messages.trigger_state`.
  final String? triggerState;

  /// 03 `messages.trigger_state_reason`.
  final String? triggerStateReason;

  /// 03 `messages.trigger_state_at`.
  final DateTime? triggerStateAt;

  /// 03 `messages.silent`.
  final bool silent;

  /// API `Message.mention_ids` as a JSON array (03 `mentions` of every principal).
  final String mentionIds;

  /// 03 `pins` as a flag; `pin.*` set it without changing `version` (04 9 item 3).
  final bool pinned;

  /// 03 `messages.version`.
  final int version;

  /// 03 `messages.edited_at`.
  final DateTime? editedAt;

  /// 03 `messages.deleted_at`; set on a tombstone.
  final DateTime? deletedAt;

  /// 03 `messages.created_at`.
  final DateTime createdAt;

  /// 03 `messages.team_handle` (FIX-TEAM-MEMBER-ATTRIBUTION); last, where the migration to
  /// version 17 adds it.
  final String? teamHandle;
  const MessageRow({
    required this.id,
    required this.threadId,
    required this.channelId,
    required this.threadSeq,
    required this.authorPrincipalId,
    required this.clientMsgId,
    required this.origin,
    required this.kind,
    this.systemCode,
    required this.contentMd,
    required this.contentFormat,
    required this.contentTruncated,
    this.replyToMessageId,
    this.runId,
    this.triggerState,
    this.triggerStateReason,
    this.triggerStateAt,
    required this.silent,
    required this.mentionIds,
    required this.pinned,
    required this.version,
    this.editedAt,
    this.deletedAt,
    required this.createdAt,
    this.teamHandle,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    map['thread_seq'] = Variable<int>(threadSeq);
    map['author_principal_id'] = Variable<String>(authorPrincipalId);
    map['client_msg_id'] = Variable<String>(clientMsgId);
    map['origin'] = Variable<String>(origin);
    map['kind'] = Variable<String>(kind);
    if (!nullToAbsent || systemCode != null) {
      map['system_code'] = Variable<String>(systemCode);
    }
    map['content_md'] = Variable<String>(contentMd);
    map['content_format'] = Variable<int>(contentFormat);
    map['content_truncated'] = Variable<bool>(contentTruncated);
    if (!nullToAbsent || replyToMessageId != null) {
      map['reply_to_message_id'] = Variable<String>(replyToMessageId);
    }
    if (!nullToAbsent || runId != null) {
      map['run_id'] = Variable<String>(runId);
    }
    if (!nullToAbsent || triggerState != null) {
      map['trigger_state'] = Variable<String>(triggerState);
    }
    if (!nullToAbsent || triggerStateReason != null) {
      map['trigger_state_reason'] = Variable<String>(triggerStateReason);
    }
    if (!nullToAbsent || triggerStateAt != null) {
      map['trigger_state_at'] = Variable<DateTime>(triggerStateAt);
    }
    map['silent'] = Variable<bool>(silent);
    map['mention_ids'] = Variable<String>(mentionIds);
    map['pinned'] = Variable<bool>(pinned);
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || editedAt != null) {
      map['edited_at'] = Variable<DateTime>(editedAt);
    }
    if (!nullToAbsent || deletedAt != null) {
      map['deleted_at'] = Variable<DateTime>(deletedAt);
    }
    map['created_at'] = Variable<DateTime>(createdAt);
    if (!nullToAbsent || teamHandle != null) {
      map['team_handle'] = Variable<String>(teamHandle);
    }
    return map;
  }

  MessagesCompanion toCompanion(bool nullToAbsent) {
    return MessagesCompanion(
      id: Value(id),
      threadId: Value(threadId),
      channelId: Value(channelId),
      threadSeq: Value(threadSeq),
      authorPrincipalId: Value(authorPrincipalId),
      clientMsgId: Value(clientMsgId),
      origin: Value(origin),
      kind: Value(kind),
      systemCode: systemCode == null && nullToAbsent
          ? const Value.absent()
          : Value(systemCode),
      contentMd: Value(contentMd),
      contentFormat: Value(contentFormat),
      contentTruncated: Value(contentTruncated),
      replyToMessageId: replyToMessageId == null && nullToAbsent
          ? const Value.absent()
          : Value(replyToMessageId),
      runId: runId == null && nullToAbsent
          ? const Value.absent()
          : Value(runId),
      triggerState: triggerState == null && nullToAbsent
          ? const Value.absent()
          : Value(triggerState),
      triggerStateReason: triggerStateReason == null && nullToAbsent
          ? const Value.absent()
          : Value(triggerStateReason),
      triggerStateAt: triggerStateAt == null && nullToAbsent
          ? const Value.absent()
          : Value(triggerStateAt),
      silent: Value(silent),
      mentionIds: Value(mentionIds),
      pinned: Value(pinned),
      version: Value(version),
      editedAt: editedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(editedAt),
      deletedAt: deletedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(deletedAt),
      createdAt: Value(createdAt),
      teamHandle: teamHandle == null && nullToAbsent
          ? const Value.absent()
          : Value(teamHandle),
    );
  }

  factory MessageRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return MessageRow(
      id: serializer.fromJson<String>(json['id']),
      threadId: serializer.fromJson<String>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
      threadSeq: serializer.fromJson<int>(json['threadSeq']),
      authorPrincipalId: serializer.fromJson<String>(json['authorPrincipalId']),
      clientMsgId: serializer.fromJson<String>(json['clientMsgId']),
      origin: serializer.fromJson<String>(json['origin']),
      kind: serializer.fromJson<String>(json['kind']),
      systemCode: serializer.fromJson<String?>(json['systemCode']),
      contentMd: serializer.fromJson<String>(json['contentMd']),
      contentFormat: serializer.fromJson<int>(json['contentFormat']),
      contentTruncated: serializer.fromJson<bool>(json['contentTruncated']),
      replyToMessageId: serializer.fromJson<String?>(json['replyToMessageId']),
      runId: serializer.fromJson<String?>(json['runId']),
      triggerState: serializer.fromJson<String?>(json['triggerState']),
      triggerStateReason: serializer.fromJson<String?>(
        json['triggerStateReason'],
      ),
      triggerStateAt: serializer.fromJson<DateTime?>(json['triggerStateAt']),
      silent: serializer.fromJson<bool>(json['silent']),
      mentionIds: serializer.fromJson<String>(json['mentionIds']),
      pinned: serializer.fromJson<bool>(json['pinned']),
      version: serializer.fromJson<int>(json['version']),
      editedAt: serializer.fromJson<DateTime?>(json['editedAt']),
      deletedAt: serializer.fromJson<DateTime?>(json['deletedAt']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      teamHandle: serializer.fromJson<String?>(json['teamHandle']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'threadId': serializer.toJson<String>(threadId),
      'channelId': serializer.toJson<String>(channelId),
      'threadSeq': serializer.toJson<int>(threadSeq),
      'authorPrincipalId': serializer.toJson<String>(authorPrincipalId),
      'clientMsgId': serializer.toJson<String>(clientMsgId),
      'origin': serializer.toJson<String>(origin),
      'kind': serializer.toJson<String>(kind),
      'systemCode': serializer.toJson<String?>(systemCode),
      'contentMd': serializer.toJson<String>(contentMd),
      'contentFormat': serializer.toJson<int>(contentFormat),
      'contentTruncated': serializer.toJson<bool>(contentTruncated),
      'replyToMessageId': serializer.toJson<String?>(replyToMessageId),
      'runId': serializer.toJson<String?>(runId),
      'triggerState': serializer.toJson<String?>(triggerState),
      'triggerStateReason': serializer.toJson<String?>(triggerStateReason),
      'triggerStateAt': serializer.toJson<DateTime?>(triggerStateAt),
      'silent': serializer.toJson<bool>(silent),
      'mentionIds': serializer.toJson<String>(mentionIds),
      'pinned': serializer.toJson<bool>(pinned),
      'version': serializer.toJson<int>(version),
      'editedAt': serializer.toJson<DateTime?>(editedAt),
      'deletedAt': serializer.toJson<DateTime?>(deletedAt),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'teamHandle': serializer.toJson<String?>(teamHandle),
    };
  }

  MessageRow copyWith({
    String? id,
    String? threadId,
    String? channelId,
    int? threadSeq,
    String? authorPrincipalId,
    String? clientMsgId,
    String? origin,
    String? kind,
    Value<String?> systemCode = const Value.absent(),
    String? contentMd,
    int? contentFormat,
    bool? contentTruncated,
    Value<String?> replyToMessageId = const Value.absent(),
    Value<String?> runId = const Value.absent(),
    Value<String?> triggerState = const Value.absent(),
    Value<String?> triggerStateReason = const Value.absent(),
    Value<DateTime?> triggerStateAt = const Value.absent(),
    bool? silent,
    String? mentionIds,
    bool? pinned,
    int? version,
    Value<DateTime?> editedAt = const Value.absent(),
    Value<DateTime?> deletedAt = const Value.absent(),
    DateTime? createdAt,
    Value<String?> teamHandle = const Value.absent(),
  }) => MessageRow(
    id: id ?? this.id,
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
    threadSeq: threadSeq ?? this.threadSeq,
    authorPrincipalId: authorPrincipalId ?? this.authorPrincipalId,
    clientMsgId: clientMsgId ?? this.clientMsgId,
    origin: origin ?? this.origin,
    kind: kind ?? this.kind,
    systemCode: systemCode.present ? systemCode.value : this.systemCode,
    contentMd: contentMd ?? this.contentMd,
    contentFormat: contentFormat ?? this.contentFormat,
    contentTruncated: contentTruncated ?? this.contentTruncated,
    replyToMessageId: replyToMessageId.present
        ? replyToMessageId.value
        : this.replyToMessageId,
    runId: runId.present ? runId.value : this.runId,
    triggerState: triggerState.present ? triggerState.value : this.triggerState,
    triggerStateReason: triggerStateReason.present
        ? triggerStateReason.value
        : this.triggerStateReason,
    triggerStateAt: triggerStateAt.present
        ? triggerStateAt.value
        : this.triggerStateAt,
    silent: silent ?? this.silent,
    mentionIds: mentionIds ?? this.mentionIds,
    pinned: pinned ?? this.pinned,
    version: version ?? this.version,
    editedAt: editedAt.present ? editedAt.value : this.editedAt,
    deletedAt: deletedAt.present ? deletedAt.value : this.deletedAt,
    createdAt: createdAt ?? this.createdAt,
    teamHandle: teamHandle.present ? teamHandle.value : this.teamHandle,
  );
  MessageRow copyWithCompanion(MessagesCompanion data) {
    return MessageRow(
      id: data.id.present ? data.id.value : this.id,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      threadSeq: data.threadSeq.present ? data.threadSeq.value : this.threadSeq,
      authorPrincipalId: data.authorPrincipalId.present
          ? data.authorPrincipalId.value
          : this.authorPrincipalId,
      clientMsgId: data.clientMsgId.present
          ? data.clientMsgId.value
          : this.clientMsgId,
      origin: data.origin.present ? data.origin.value : this.origin,
      kind: data.kind.present ? data.kind.value : this.kind,
      systemCode: data.systemCode.present
          ? data.systemCode.value
          : this.systemCode,
      contentMd: data.contentMd.present ? data.contentMd.value : this.contentMd,
      contentFormat: data.contentFormat.present
          ? data.contentFormat.value
          : this.contentFormat,
      contentTruncated: data.contentTruncated.present
          ? data.contentTruncated.value
          : this.contentTruncated,
      replyToMessageId: data.replyToMessageId.present
          ? data.replyToMessageId.value
          : this.replyToMessageId,
      runId: data.runId.present ? data.runId.value : this.runId,
      triggerState: data.triggerState.present
          ? data.triggerState.value
          : this.triggerState,
      triggerStateReason: data.triggerStateReason.present
          ? data.triggerStateReason.value
          : this.triggerStateReason,
      triggerStateAt: data.triggerStateAt.present
          ? data.triggerStateAt.value
          : this.triggerStateAt,
      silent: data.silent.present ? data.silent.value : this.silent,
      mentionIds: data.mentionIds.present
          ? data.mentionIds.value
          : this.mentionIds,
      pinned: data.pinned.present ? data.pinned.value : this.pinned,
      version: data.version.present ? data.version.value : this.version,
      editedAt: data.editedAt.present ? data.editedAt.value : this.editedAt,
      deletedAt: data.deletedAt.present ? data.deletedAt.value : this.deletedAt,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      teamHandle: data.teamHandle.present
          ? data.teamHandle.value
          : this.teamHandle,
    );
  }

  @override
  String toString() {
    return (StringBuffer('MessageRow(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('threadSeq: $threadSeq, ')
          ..write('authorPrincipalId: $authorPrincipalId, ')
          ..write('clientMsgId: $clientMsgId, ')
          ..write('origin: $origin, ')
          ..write('kind: $kind, ')
          ..write('systemCode: $systemCode, ')
          ..write('contentMd: $contentMd, ')
          ..write('contentFormat: $contentFormat, ')
          ..write('contentTruncated: $contentTruncated, ')
          ..write('replyToMessageId: $replyToMessageId, ')
          ..write('runId: $runId, ')
          ..write('triggerState: $triggerState, ')
          ..write('triggerStateReason: $triggerStateReason, ')
          ..write('triggerStateAt: $triggerStateAt, ')
          ..write('silent: $silent, ')
          ..write('mentionIds: $mentionIds, ')
          ..write('pinned: $pinned, ')
          ..write('version: $version, ')
          ..write('editedAt: $editedAt, ')
          ..write('deletedAt: $deletedAt, ')
          ..write('createdAt: $createdAt, ')
          ..write('teamHandle: $teamHandle')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hashAll([
    id,
    threadId,
    channelId,
    threadSeq,
    authorPrincipalId,
    clientMsgId,
    origin,
    kind,
    systemCode,
    contentMd,
    contentFormat,
    contentTruncated,
    replyToMessageId,
    runId,
    triggerState,
    triggerStateReason,
    triggerStateAt,
    silent,
    mentionIds,
    pinned,
    version,
    editedAt,
    deletedAt,
    createdAt,
    teamHandle,
  ]);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is MessageRow &&
          other.id == this.id &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.threadSeq == this.threadSeq &&
          other.authorPrincipalId == this.authorPrincipalId &&
          other.clientMsgId == this.clientMsgId &&
          other.origin == this.origin &&
          other.kind == this.kind &&
          other.systemCode == this.systemCode &&
          other.contentMd == this.contentMd &&
          other.contentFormat == this.contentFormat &&
          other.contentTruncated == this.contentTruncated &&
          other.replyToMessageId == this.replyToMessageId &&
          other.runId == this.runId &&
          other.triggerState == this.triggerState &&
          other.triggerStateReason == this.triggerStateReason &&
          other.triggerStateAt == this.triggerStateAt &&
          other.silent == this.silent &&
          other.mentionIds == this.mentionIds &&
          other.pinned == this.pinned &&
          other.version == this.version &&
          other.editedAt == this.editedAt &&
          other.deletedAt == this.deletedAt &&
          other.createdAt == this.createdAt &&
          other.teamHandle == this.teamHandle);
}

class MessagesCompanion extends UpdateCompanion<MessageRow> {
  final Value<String> id;
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<int> threadSeq;
  final Value<String> authorPrincipalId;
  final Value<String> clientMsgId;
  final Value<String> origin;
  final Value<String> kind;
  final Value<String?> systemCode;
  final Value<String> contentMd;
  final Value<int> contentFormat;
  final Value<bool> contentTruncated;
  final Value<String?> replyToMessageId;
  final Value<String?> runId;
  final Value<String?> triggerState;
  final Value<String?> triggerStateReason;
  final Value<DateTime?> triggerStateAt;
  final Value<bool> silent;
  final Value<String> mentionIds;
  final Value<bool> pinned;
  final Value<int> version;
  final Value<DateTime?> editedAt;
  final Value<DateTime?> deletedAt;
  final Value<DateTime> createdAt;
  final Value<String?> teamHandle;
  final Value<int> rowid;
  const MessagesCompanion({
    this.id = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.threadSeq = const Value.absent(),
    this.authorPrincipalId = const Value.absent(),
    this.clientMsgId = const Value.absent(),
    this.origin = const Value.absent(),
    this.kind = const Value.absent(),
    this.systemCode = const Value.absent(),
    this.contentMd = const Value.absent(),
    this.contentFormat = const Value.absent(),
    this.contentTruncated = const Value.absent(),
    this.replyToMessageId = const Value.absent(),
    this.runId = const Value.absent(),
    this.triggerState = const Value.absent(),
    this.triggerStateReason = const Value.absent(),
    this.triggerStateAt = const Value.absent(),
    this.silent = const Value.absent(),
    this.mentionIds = const Value.absent(),
    this.pinned = const Value.absent(),
    this.version = const Value.absent(),
    this.editedAt = const Value.absent(),
    this.deletedAt = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.teamHandle = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  MessagesCompanion.insert({
    required String id,
    required String threadId,
    required String channelId,
    required int threadSeq,
    required String authorPrincipalId,
    required String clientMsgId,
    required String origin,
    required String kind,
    this.systemCode = const Value.absent(),
    required String contentMd,
    required int contentFormat,
    required bool contentTruncated,
    this.replyToMessageId = const Value.absent(),
    this.runId = const Value.absent(),
    this.triggerState = const Value.absent(),
    this.triggerStateReason = const Value.absent(),
    this.triggerStateAt = const Value.absent(),
    required bool silent,
    required String mentionIds,
    required bool pinned,
    required int version,
    this.editedAt = const Value.absent(),
    this.deletedAt = const Value.absent(),
    required DateTime createdAt,
    this.teamHandle = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       threadId = Value(threadId),
       channelId = Value(channelId),
       threadSeq = Value(threadSeq),
       authorPrincipalId = Value(authorPrincipalId),
       clientMsgId = Value(clientMsgId),
       origin = Value(origin),
       kind = Value(kind),
       contentMd = Value(contentMd),
       contentFormat = Value(contentFormat),
       contentTruncated = Value(contentTruncated),
       silent = Value(silent),
       mentionIds = Value(mentionIds),
       pinned = Value(pinned),
       version = Value(version),
       createdAt = Value(createdAt);
  static Insertable<MessageRow> custom({
    Expression<String>? id,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<int>? threadSeq,
    Expression<String>? authorPrincipalId,
    Expression<String>? clientMsgId,
    Expression<String>? origin,
    Expression<String>? kind,
    Expression<String>? systemCode,
    Expression<String>? contentMd,
    Expression<int>? contentFormat,
    Expression<bool>? contentTruncated,
    Expression<String>? replyToMessageId,
    Expression<String>? runId,
    Expression<String>? triggerState,
    Expression<String>? triggerStateReason,
    Expression<DateTime>? triggerStateAt,
    Expression<bool>? silent,
    Expression<String>? mentionIds,
    Expression<bool>? pinned,
    Expression<int>? version,
    Expression<DateTime>? editedAt,
    Expression<DateTime>? deletedAt,
    Expression<DateTime>? createdAt,
    Expression<String>? teamHandle,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (threadSeq != null) 'thread_seq': threadSeq,
      if (authorPrincipalId != null) 'author_principal_id': authorPrincipalId,
      if (clientMsgId != null) 'client_msg_id': clientMsgId,
      if (origin != null) 'origin': origin,
      if (kind != null) 'kind': kind,
      if (systemCode != null) 'system_code': systemCode,
      if (contentMd != null) 'content_md': contentMd,
      if (contentFormat != null) 'content_format': contentFormat,
      if (contentTruncated != null) 'content_truncated': contentTruncated,
      if (replyToMessageId != null) 'reply_to_message_id': replyToMessageId,
      if (runId != null) 'run_id': runId,
      if (triggerState != null) 'trigger_state': triggerState,
      if (triggerStateReason != null)
        'trigger_state_reason': triggerStateReason,
      if (triggerStateAt != null) 'trigger_state_at': triggerStateAt,
      if (silent != null) 'silent': silent,
      if (mentionIds != null) 'mention_ids': mentionIds,
      if (pinned != null) 'pinned': pinned,
      if (version != null) 'version': version,
      if (editedAt != null) 'edited_at': editedAt,
      if (deletedAt != null) 'deleted_at': deletedAt,
      if (createdAt != null) 'created_at': createdAt,
      if (teamHandle != null) 'team_handle': teamHandle,
      if (rowid != null) 'rowid': rowid,
    });
  }

  MessagesCompanion copyWith({
    Value<String>? id,
    Value<String>? threadId,
    Value<String>? channelId,
    Value<int>? threadSeq,
    Value<String>? authorPrincipalId,
    Value<String>? clientMsgId,
    Value<String>? origin,
    Value<String>? kind,
    Value<String?>? systemCode,
    Value<String>? contentMd,
    Value<int>? contentFormat,
    Value<bool>? contentTruncated,
    Value<String?>? replyToMessageId,
    Value<String?>? runId,
    Value<String?>? triggerState,
    Value<String?>? triggerStateReason,
    Value<DateTime?>? triggerStateAt,
    Value<bool>? silent,
    Value<String>? mentionIds,
    Value<bool>? pinned,
    Value<int>? version,
    Value<DateTime?>? editedAt,
    Value<DateTime?>? deletedAt,
    Value<DateTime>? createdAt,
    Value<String?>? teamHandle,
    Value<int>? rowid,
  }) {
    return MessagesCompanion(
      id: id ?? this.id,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      threadSeq: threadSeq ?? this.threadSeq,
      authorPrincipalId: authorPrincipalId ?? this.authorPrincipalId,
      clientMsgId: clientMsgId ?? this.clientMsgId,
      origin: origin ?? this.origin,
      kind: kind ?? this.kind,
      systemCode: systemCode ?? this.systemCode,
      contentMd: contentMd ?? this.contentMd,
      contentFormat: contentFormat ?? this.contentFormat,
      contentTruncated: contentTruncated ?? this.contentTruncated,
      replyToMessageId: replyToMessageId ?? this.replyToMessageId,
      runId: runId ?? this.runId,
      triggerState: triggerState ?? this.triggerState,
      triggerStateReason: triggerStateReason ?? this.triggerStateReason,
      triggerStateAt: triggerStateAt ?? this.triggerStateAt,
      silent: silent ?? this.silent,
      mentionIds: mentionIds ?? this.mentionIds,
      pinned: pinned ?? this.pinned,
      version: version ?? this.version,
      editedAt: editedAt ?? this.editedAt,
      deletedAt: deletedAt ?? this.deletedAt,
      createdAt: createdAt ?? this.createdAt,
      teamHandle: teamHandle ?? this.teamHandle,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (threadSeq.present) {
      map['thread_seq'] = Variable<int>(threadSeq.value);
    }
    if (authorPrincipalId.present) {
      map['author_principal_id'] = Variable<String>(authorPrincipalId.value);
    }
    if (clientMsgId.present) {
      map['client_msg_id'] = Variable<String>(clientMsgId.value);
    }
    if (origin.present) {
      map['origin'] = Variable<String>(origin.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (systemCode.present) {
      map['system_code'] = Variable<String>(systemCode.value);
    }
    if (contentMd.present) {
      map['content_md'] = Variable<String>(contentMd.value);
    }
    if (contentFormat.present) {
      map['content_format'] = Variable<int>(contentFormat.value);
    }
    if (contentTruncated.present) {
      map['content_truncated'] = Variable<bool>(contentTruncated.value);
    }
    if (replyToMessageId.present) {
      map['reply_to_message_id'] = Variable<String>(replyToMessageId.value);
    }
    if (runId.present) {
      map['run_id'] = Variable<String>(runId.value);
    }
    if (triggerState.present) {
      map['trigger_state'] = Variable<String>(triggerState.value);
    }
    if (triggerStateReason.present) {
      map['trigger_state_reason'] = Variable<String>(triggerStateReason.value);
    }
    if (triggerStateAt.present) {
      map['trigger_state_at'] = Variable<DateTime>(triggerStateAt.value);
    }
    if (silent.present) {
      map['silent'] = Variable<bool>(silent.value);
    }
    if (mentionIds.present) {
      map['mention_ids'] = Variable<String>(mentionIds.value);
    }
    if (pinned.present) {
      map['pinned'] = Variable<bool>(pinned.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (editedAt.present) {
      map['edited_at'] = Variable<DateTime>(editedAt.value);
    }
    if (deletedAt.present) {
      map['deleted_at'] = Variable<DateTime>(deletedAt.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (teamHandle.present) {
      map['team_handle'] = Variable<String>(teamHandle.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('MessagesCompanion(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('threadSeq: $threadSeq, ')
          ..write('authorPrincipalId: $authorPrincipalId, ')
          ..write('clientMsgId: $clientMsgId, ')
          ..write('origin: $origin, ')
          ..write('kind: $kind, ')
          ..write('systemCode: $systemCode, ')
          ..write('contentMd: $contentMd, ')
          ..write('contentFormat: $contentFormat, ')
          ..write('contentTruncated: $contentTruncated, ')
          ..write('replyToMessageId: $replyToMessageId, ')
          ..write('runId: $runId, ')
          ..write('triggerState: $triggerState, ')
          ..write('triggerStateReason: $triggerStateReason, ')
          ..write('triggerStateAt: $triggerStateAt, ')
          ..write('silent: $silent, ')
          ..write('mentionIds: $mentionIds, ')
          ..write('pinned: $pinned, ')
          ..write('version: $version, ')
          ..write('editedAt: $editedAt, ')
          ..write('deletedAt: $deletedAt, ')
          ..write('createdAt: $createdAt, ')
          ..write('teamHandle: $teamHandle, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ReactionsSummaryTable extends ReactionsSummary
    with TableInfo<$ReactionsSummaryTable, ReactionSummaryRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ReactionsSummaryTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _messageIdMeta = const VerificationMeta(
    'messageId',
  );
  @override
  late final GeneratedColumn<String> messageId = GeneratedColumn<String>(
    'message_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _emojiMeta = const VerificationMeta('emoji');
  @override
  late final GeneratedColumn<String> emoji = GeneratedColumn<String>(
    'emoji',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _countMeta = const VerificationMeta('count');
  @override
  late final GeneratedColumn<int> count = GeneratedColumn<int>(
    'count',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _meMeta = const VerificationMeta('me');
  @override
  late final GeneratedColumn<bool> me = GeneratedColumn<bool>(
    'me',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("me" IN (0, 1))',
    ),
  );
  @override
  List<GeneratedColumn> get $columns => [messageId, emoji, count, me];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'reactions_summary';
  @override
  VerificationContext validateIntegrity(
    Insertable<ReactionSummaryRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('message_id')) {
      context.handle(
        _messageIdMeta,
        messageId.isAcceptableOrUnknown(data['message_id']!, _messageIdMeta),
      );
    } else if (isInserting) {
      context.missing(_messageIdMeta);
    }
    if (data.containsKey('emoji')) {
      context.handle(
        _emojiMeta,
        emoji.isAcceptableOrUnknown(data['emoji']!, _emojiMeta),
      );
    } else if (isInserting) {
      context.missing(_emojiMeta);
    }
    if (data.containsKey('count')) {
      context.handle(
        _countMeta,
        count.isAcceptableOrUnknown(data['count']!, _countMeta),
      );
    } else if (isInserting) {
      context.missing(_countMeta);
    }
    if (data.containsKey('me')) {
      context.handle(_meMeta, me.isAcceptableOrUnknown(data['me']!, _meMeta));
    } else if (isInserting) {
      context.missing(_meMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {messageId, emoji};
  @override
  ReactionSummaryRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ReactionSummaryRow(
      messageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}message_id'],
      )!,
      emoji: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}emoji'],
      )!,
      count: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}count'],
      )!,
      me: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}me'],
      )!,
    );
  }

  @override
  $ReactionsSummaryTable createAlias(String alias) {
    return $ReactionsSummaryTable(attachedDatabase, alias);
  }
}

class ReactionSummaryRow extends DataClass
    implements Insertable<ReactionSummaryRow> {
  /// 03 `reactions.message_id`.
  final String messageId;

  /// 03 `reactions.emoji`.
  final String emoji;

  /// Number of reactions with this emoji.
  final int count;

  /// Whether the person reacted with this emoji.
  final bool me;
  const ReactionSummaryRow({
    required this.messageId,
    required this.emoji,
    required this.count,
    required this.me,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['message_id'] = Variable<String>(messageId);
    map['emoji'] = Variable<String>(emoji);
    map['count'] = Variable<int>(count);
    map['me'] = Variable<bool>(me);
    return map;
  }

  ReactionsSummaryCompanion toCompanion(bool nullToAbsent) {
    return ReactionsSummaryCompanion(
      messageId: Value(messageId),
      emoji: Value(emoji),
      count: Value(count),
      me: Value(me),
    );
  }

  factory ReactionSummaryRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ReactionSummaryRow(
      messageId: serializer.fromJson<String>(json['messageId']),
      emoji: serializer.fromJson<String>(json['emoji']),
      count: serializer.fromJson<int>(json['count']),
      me: serializer.fromJson<bool>(json['me']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'messageId': serializer.toJson<String>(messageId),
      'emoji': serializer.toJson<String>(emoji),
      'count': serializer.toJson<int>(count),
      'me': serializer.toJson<bool>(me),
    };
  }

  ReactionSummaryRow copyWith({
    String? messageId,
    String? emoji,
    int? count,
    bool? me,
  }) => ReactionSummaryRow(
    messageId: messageId ?? this.messageId,
    emoji: emoji ?? this.emoji,
    count: count ?? this.count,
    me: me ?? this.me,
  );
  ReactionSummaryRow copyWithCompanion(ReactionsSummaryCompanion data) {
    return ReactionSummaryRow(
      messageId: data.messageId.present ? data.messageId.value : this.messageId,
      emoji: data.emoji.present ? data.emoji.value : this.emoji,
      count: data.count.present ? data.count.value : this.count,
      me: data.me.present ? data.me.value : this.me,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ReactionSummaryRow(')
          ..write('messageId: $messageId, ')
          ..write('emoji: $emoji, ')
          ..write('count: $count, ')
          ..write('me: $me')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(messageId, emoji, count, me);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ReactionSummaryRow &&
          other.messageId == this.messageId &&
          other.emoji == this.emoji &&
          other.count == this.count &&
          other.me == this.me);
}

class ReactionsSummaryCompanion extends UpdateCompanion<ReactionSummaryRow> {
  final Value<String> messageId;
  final Value<String> emoji;
  final Value<int> count;
  final Value<bool> me;
  final Value<int> rowid;
  const ReactionsSummaryCompanion({
    this.messageId = const Value.absent(),
    this.emoji = const Value.absent(),
    this.count = const Value.absent(),
    this.me = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ReactionsSummaryCompanion.insert({
    required String messageId,
    required String emoji,
    required int count,
    required bool me,
    this.rowid = const Value.absent(),
  }) : messageId = Value(messageId),
       emoji = Value(emoji),
       count = Value(count),
       me = Value(me);
  static Insertable<ReactionSummaryRow> custom({
    Expression<String>? messageId,
    Expression<String>? emoji,
    Expression<int>? count,
    Expression<bool>? me,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (messageId != null) 'message_id': messageId,
      if (emoji != null) 'emoji': emoji,
      if (count != null) 'count': count,
      if (me != null) 'me': me,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ReactionsSummaryCompanion copyWith({
    Value<String>? messageId,
    Value<String>? emoji,
    Value<int>? count,
    Value<bool>? me,
    Value<int>? rowid,
  }) {
    return ReactionsSummaryCompanion(
      messageId: messageId ?? this.messageId,
      emoji: emoji ?? this.emoji,
      count: count ?? this.count,
      me: me ?? this.me,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (messageId.present) {
      map['message_id'] = Variable<String>(messageId.value);
    }
    if (emoji.present) {
      map['emoji'] = Variable<String>(emoji.value);
    }
    if (count.present) {
      map['count'] = Variable<int>(count.value);
    }
    if (me.present) {
      map['me'] = Variable<bool>(me.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ReactionsSummaryCompanion(')
          ..write('messageId: $messageId, ')
          ..write('emoji: $emoji, ')
          ..write('count: $count, ')
          ..write('me: $me, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $MyMentionsTable extends MyMentions
    with TableInfo<$MyMentionsTable, MentionRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $MyMentionsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _messageIdMeta = const VerificationMeta(
    'messageId',
  );
  @override
  late final GeneratedColumn<String> messageId = GeneratedColumn<String>(
    'message_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _principalIdMeta = const VerificationMeta(
    'principalId',
  );
  @override
  late final GeneratedColumn<String> principalId = GeneratedColumn<String>(
    'principal_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [messageId, principalId, threadId];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'my_mentions';
  @override
  VerificationContext validateIntegrity(
    Insertable<MentionRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('message_id')) {
      context.handle(
        _messageIdMeta,
        messageId.isAcceptableOrUnknown(data['message_id']!, _messageIdMeta),
      );
    } else if (isInserting) {
      context.missing(_messageIdMeta);
    }
    if (data.containsKey('principal_id')) {
      context.handle(
        _principalIdMeta,
        principalId.isAcceptableOrUnknown(
          data['principal_id']!,
          _principalIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_principalIdMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {messageId, principalId};
  @override
  MentionRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return MentionRow(
      messageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}message_id'],
      )!,
      principalId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}principal_id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
    );
  }

  @override
  $MyMentionsTable createAlias(String alias) {
    return $MyMentionsTable(attachedDatabase, alias);
  }
}

class MentionRow extends DataClass implements Insertable<MentionRow> {
  /// 03 `mentions.message_id`.
  final String messageId;

  /// 03 `mentions.principal_id`.
  final String principalId;

  /// 03 `mentions.thread_id`.
  final String threadId;
  const MentionRow({
    required this.messageId,
    required this.principalId,
    required this.threadId,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['message_id'] = Variable<String>(messageId);
    map['principal_id'] = Variable<String>(principalId);
    map['thread_id'] = Variable<String>(threadId);
    return map;
  }

  MyMentionsCompanion toCompanion(bool nullToAbsent) {
    return MyMentionsCompanion(
      messageId: Value(messageId),
      principalId: Value(principalId),
      threadId: Value(threadId),
    );
  }

  factory MentionRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return MentionRow(
      messageId: serializer.fromJson<String>(json['messageId']),
      principalId: serializer.fromJson<String>(json['principalId']),
      threadId: serializer.fromJson<String>(json['threadId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'messageId': serializer.toJson<String>(messageId),
      'principalId': serializer.toJson<String>(principalId),
      'threadId': serializer.toJson<String>(threadId),
    };
  }

  MentionRow copyWith({
    String? messageId,
    String? principalId,
    String? threadId,
  }) => MentionRow(
    messageId: messageId ?? this.messageId,
    principalId: principalId ?? this.principalId,
    threadId: threadId ?? this.threadId,
  );
  MentionRow copyWithCompanion(MyMentionsCompanion data) {
    return MentionRow(
      messageId: data.messageId.present ? data.messageId.value : this.messageId,
      principalId: data.principalId.present
          ? data.principalId.value
          : this.principalId,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('MentionRow(')
          ..write('messageId: $messageId, ')
          ..write('principalId: $principalId, ')
          ..write('threadId: $threadId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(messageId, principalId, threadId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is MentionRow &&
          other.messageId == this.messageId &&
          other.principalId == this.principalId &&
          other.threadId == this.threadId);
}

class MyMentionsCompanion extends UpdateCompanion<MentionRow> {
  final Value<String> messageId;
  final Value<String> principalId;
  final Value<String> threadId;
  final Value<int> rowid;
  const MyMentionsCompanion({
    this.messageId = const Value.absent(),
    this.principalId = const Value.absent(),
    this.threadId = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  MyMentionsCompanion.insert({
    required String messageId,
    required String principalId,
    required String threadId,
    this.rowid = const Value.absent(),
  }) : messageId = Value(messageId),
       principalId = Value(principalId),
       threadId = Value(threadId);
  static Insertable<MentionRow> custom({
    Expression<String>? messageId,
    Expression<String>? principalId,
    Expression<String>? threadId,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (messageId != null) 'message_id': messageId,
      if (principalId != null) 'principal_id': principalId,
      if (threadId != null) 'thread_id': threadId,
      if (rowid != null) 'rowid': rowid,
    });
  }

  MyMentionsCompanion copyWith({
    Value<String>? messageId,
    Value<String>? principalId,
    Value<String>? threadId,
    Value<int>? rowid,
  }) {
    return MyMentionsCompanion(
      messageId: messageId ?? this.messageId,
      principalId: principalId ?? this.principalId,
      threadId: threadId ?? this.threadId,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (messageId.present) {
      map['message_id'] = Variable<String>(messageId.value);
    }
    if (principalId.present) {
      map['principal_id'] = Variable<String>(principalId.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('MyMentionsCompanion(')
          ..write('messageId: $messageId, ')
          ..write('principalId: $principalId, ')
          ..write('threadId: $threadId, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $MessageComponentsTable extends MessageComponents
    with TableInfo<$MessageComponentsTable, MessageComponentRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $MessageComponentsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _messageIdMeta = const VerificationMeta(
    'messageId',
  );
  @override
  late final GeneratedColumn<String> messageId = GeneratedColumn<String>(
    'message_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _customIdMeta = const VerificationMeta(
    'customId',
  );
  @override
  late final GeneratedColumn<String> customId = GeneratedColumn<String>(
    'custom_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _typeMeta = const VerificationMeta('type');
  @override
  late final GeneratedColumn<String> type = GeneratedColumn<String>(
    'type',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _definitionMeta = const VerificationMeta(
    'definition',
  );
  @override
  late final GeneratedColumn<String> definition = GeneratedColumn<String>(
    'definition',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _positionMeta = const VerificationMeta(
    'position',
  );
  @override
  late final GeneratedColumn<int> position = GeneratedColumn<int>(
    'position',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _singleUseMeta = const VerificationMeta(
    'singleUse',
  );
  @override
  late final GeneratedColumn<bool> singleUse = GeneratedColumn<bool>(
    'single_use',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("single_use" IN (0, 1))',
    ),
  );
  static const VerificationMeta _requiredCapabilityMeta =
      const VerificationMeta('requiredCapability');
  @override
  late final GeneratedColumn<String> requiredCapability =
      GeneratedColumn<String>(
        'required_capability',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _restrictedToMeta = const VerificationMeta(
    'restrictedTo',
  );
  @override
  late final GeneratedColumn<String> restrictedTo = GeneratedColumn<String>(
    'restricted_to',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _runIdMeta = const VerificationMeta('runId');
  @override
  late final GeneratedColumn<String> runId = GeneratedColumn<String>(
    'run_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _stateMeta = const VerificationMeta('state');
  @override
  late final GeneratedColumn<String> state = GeneratedColumn<String>(
    'state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _expiresAtMeta = const VerificationMeta(
    'expiresAt',
  );
  @override
  late final GeneratedColumn<DateTime> expiresAt = GeneratedColumn<DateTime>(
    'expires_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _usedByMeta = const VerificationMeta('usedBy');
  @override
  late final GeneratedColumn<String> usedBy = GeneratedColumn<String>(
    'used_by',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _usedAtMeta = const VerificationMeta('usedAt');
  @override
  late final GeneratedColumn<DateTime> usedAt = GeneratedColumn<DateTime>(
    'used_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    messageId,
    customId,
    type,
    definition,
    position,
    singleUse,
    requiredCapability,
    restrictedTo,
    runId,
    state,
    expiresAt,
    usedBy,
    usedAt,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'message_components';
  @override
  VerificationContext validateIntegrity(
    Insertable<MessageComponentRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('message_id')) {
      context.handle(
        _messageIdMeta,
        messageId.isAcceptableOrUnknown(data['message_id']!, _messageIdMeta),
      );
    } else if (isInserting) {
      context.missing(_messageIdMeta);
    }
    if (data.containsKey('custom_id')) {
      context.handle(
        _customIdMeta,
        customId.isAcceptableOrUnknown(data['custom_id']!, _customIdMeta),
      );
    } else if (isInserting) {
      context.missing(_customIdMeta);
    }
    if (data.containsKey('type')) {
      context.handle(
        _typeMeta,
        type.isAcceptableOrUnknown(data['type']!, _typeMeta),
      );
    } else if (isInserting) {
      context.missing(_typeMeta);
    }
    if (data.containsKey('definition')) {
      context.handle(
        _definitionMeta,
        definition.isAcceptableOrUnknown(data['definition']!, _definitionMeta),
      );
    } else if (isInserting) {
      context.missing(_definitionMeta);
    }
    if (data.containsKey('position')) {
      context.handle(
        _positionMeta,
        position.isAcceptableOrUnknown(data['position']!, _positionMeta),
      );
    } else if (isInserting) {
      context.missing(_positionMeta);
    }
    if (data.containsKey('single_use')) {
      context.handle(
        _singleUseMeta,
        singleUse.isAcceptableOrUnknown(data['single_use']!, _singleUseMeta),
      );
    } else if (isInserting) {
      context.missing(_singleUseMeta);
    }
    if (data.containsKey('required_capability')) {
      context.handle(
        _requiredCapabilityMeta,
        requiredCapability.isAcceptableOrUnknown(
          data['required_capability']!,
          _requiredCapabilityMeta,
        ),
      );
    }
    if (data.containsKey('restricted_to')) {
      context.handle(
        _restrictedToMeta,
        restrictedTo.isAcceptableOrUnknown(
          data['restricted_to']!,
          _restrictedToMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_restrictedToMeta);
    }
    if (data.containsKey('run_id')) {
      context.handle(
        _runIdMeta,
        runId.isAcceptableOrUnknown(data['run_id']!, _runIdMeta),
      );
    }
    if (data.containsKey('state')) {
      context.handle(
        _stateMeta,
        state.isAcceptableOrUnknown(data['state']!, _stateMeta),
      );
    } else if (isInserting) {
      context.missing(_stateMeta);
    }
    if (data.containsKey('expires_at')) {
      context.handle(
        _expiresAtMeta,
        expiresAt.isAcceptableOrUnknown(data['expires_at']!, _expiresAtMeta),
      );
    }
    if (data.containsKey('used_by')) {
      context.handle(
        _usedByMeta,
        usedBy.isAcceptableOrUnknown(data['used_by']!, _usedByMeta),
      );
    }
    if (data.containsKey('used_at')) {
      context.handle(
        _usedAtMeta,
        usedAt.isAcceptableOrUnknown(data['used_at']!, _usedAtMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  MessageComponentRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return MessageComponentRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      messageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}message_id'],
      )!,
      customId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}custom_id'],
      )!,
      type: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}type'],
      )!,
      definition: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}definition'],
      )!,
      position: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}position'],
      )!,
      singleUse: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}single_use'],
      )!,
      requiredCapability: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}required_capability'],
      ),
      restrictedTo: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}restricted_to'],
      )!,
      runId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}run_id'],
      ),
      state: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state'],
      )!,
      expiresAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}expires_at'],
      ),
      usedBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}used_by'],
      ),
      usedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}used_at'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $MessageComponentsTable createAlias(String alias) {
    return $MessageComponentsTable(attachedDatabase, alias);
  }
}

class MessageComponentRow extends DataClass
    implements Insertable<MessageComponentRow> {
  /// 03 `message_components.id`.
  final String id;

  /// 03 `message_components.message_id`.
  final String messageId;

  /// 03 `message_components.custom_id`.
  final String customId;

  /// 03 `message_components.type`.
  final String type;

  /// 03 `message_components.definition` as JSON text.
  final String definition;

  /// 03 `message_components.position`.
  final int position;

  /// 03 `message_components.single_use`.
  final bool singleUse;

  /// 03 `message_components.required_capability`.
  final String? requiredCapability;

  /// 03 `message_components.restricted_to`.
  final String restrictedTo;

  /// 03 `message_components.run_id`.
  final String? runId;

  /// 03 `message_components.state`.
  final String state;

  /// 03 `message_components.expires_at`.
  final DateTime? expiresAt;

  /// 03 `message_components.used_by`.
  final String? usedBy;

  /// 03 `message_components.used_at`.
  final DateTime? usedAt;

  /// 03 `message_components.version`.
  final int version;
  const MessageComponentRow({
    required this.id,
    required this.messageId,
    required this.customId,
    required this.type,
    required this.definition,
    required this.position,
    required this.singleUse,
    this.requiredCapability,
    required this.restrictedTo,
    this.runId,
    required this.state,
    this.expiresAt,
    this.usedBy,
    this.usedAt,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['message_id'] = Variable<String>(messageId);
    map['custom_id'] = Variable<String>(customId);
    map['type'] = Variable<String>(type);
    map['definition'] = Variable<String>(definition);
    map['position'] = Variable<int>(position);
    map['single_use'] = Variable<bool>(singleUse);
    if (!nullToAbsent || requiredCapability != null) {
      map['required_capability'] = Variable<String>(requiredCapability);
    }
    map['restricted_to'] = Variable<String>(restrictedTo);
    if (!nullToAbsent || runId != null) {
      map['run_id'] = Variable<String>(runId);
    }
    map['state'] = Variable<String>(state);
    if (!nullToAbsent || expiresAt != null) {
      map['expires_at'] = Variable<DateTime>(expiresAt);
    }
    if (!nullToAbsent || usedBy != null) {
      map['used_by'] = Variable<String>(usedBy);
    }
    if (!nullToAbsent || usedAt != null) {
      map['used_at'] = Variable<DateTime>(usedAt);
    }
    map['version'] = Variable<int>(version);
    return map;
  }

  MessageComponentsCompanion toCompanion(bool nullToAbsent) {
    return MessageComponentsCompanion(
      id: Value(id),
      messageId: Value(messageId),
      customId: Value(customId),
      type: Value(type),
      definition: Value(definition),
      position: Value(position),
      singleUse: Value(singleUse),
      requiredCapability: requiredCapability == null && nullToAbsent
          ? const Value.absent()
          : Value(requiredCapability),
      restrictedTo: Value(restrictedTo),
      runId: runId == null && nullToAbsent
          ? const Value.absent()
          : Value(runId),
      state: Value(state),
      expiresAt: expiresAt == null && nullToAbsent
          ? const Value.absent()
          : Value(expiresAt),
      usedBy: usedBy == null && nullToAbsent
          ? const Value.absent()
          : Value(usedBy),
      usedAt: usedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(usedAt),
      version: Value(version),
    );
  }

  factory MessageComponentRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return MessageComponentRow(
      id: serializer.fromJson<String>(json['id']),
      messageId: serializer.fromJson<String>(json['messageId']),
      customId: serializer.fromJson<String>(json['customId']),
      type: serializer.fromJson<String>(json['type']),
      definition: serializer.fromJson<String>(json['definition']),
      position: serializer.fromJson<int>(json['position']),
      singleUse: serializer.fromJson<bool>(json['singleUse']),
      requiredCapability: serializer.fromJson<String?>(
        json['requiredCapability'],
      ),
      restrictedTo: serializer.fromJson<String>(json['restrictedTo']),
      runId: serializer.fromJson<String?>(json['runId']),
      state: serializer.fromJson<String>(json['state']),
      expiresAt: serializer.fromJson<DateTime?>(json['expiresAt']),
      usedBy: serializer.fromJson<String?>(json['usedBy']),
      usedAt: serializer.fromJson<DateTime?>(json['usedAt']),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'messageId': serializer.toJson<String>(messageId),
      'customId': serializer.toJson<String>(customId),
      'type': serializer.toJson<String>(type),
      'definition': serializer.toJson<String>(definition),
      'position': serializer.toJson<int>(position),
      'singleUse': serializer.toJson<bool>(singleUse),
      'requiredCapability': serializer.toJson<String?>(requiredCapability),
      'restrictedTo': serializer.toJson<String>(restrictedTo),
      'runId': serializer.toJson<String?>(runId),
      'state': serializer.toJson<String>(state),
      'expiresAt': serializer.toJson<DateTime?>(expiresAt),
      'usedBy': serializer.toJson<String?>(usedBy),
      'usedAt': serializer.toJson<DateTime?>(usedAt),
      'version': serializer.toJson<int>(version),
    };
  }

  MessageComponentRow copyWith({
    String? id,
    String? messageId,
    String? customId,
    String? type,
    String? definition,
    int? position,
    bool? singleUse,
    Value<String?> requiredCapability = const Value.absent(),
    String? restrictedTo,
    Value<String?> runId = const Value.absent(),
    String? state,
    Value<DateTime?> expiresAt = const Value.absent(),
    Value<String?> usedBy = const Value.absent(),
    Value<DateTime?> usedAt = const Value.absent(),
    int? version,
  }) => MessageComponentRow(
    id: id ?? this.id,
    messageId: messageId ?? this.messageId,
    customId: customId ?? this.customId,
    type: type ?? this.type,
    definition: definition ?? this.definition,
    position: position ?? this.position,
    singleUse: singleUse ?? this.singleUse,
    requiredCapability: requiredCapability.present
        ? requiredCapability.value
        : this.requiredCapability,
    restrictedTo: restrictedTo ?? this.restrictedTo,
    runId: runId.present ? runId.value : this.runId,
    state: state ?? this.state,
    expiresAt: expiresAt.present ? expiresAt.value : this.expiresAt,
    usedBy: usedBy.present ? usedBy.value : this.usedBy,
    usedAt: usedAt.present ? usedAt.value : this.usedAt,
    version: version ?? this.version,
  );
  MessageComponentRow copyWithCompanion(MessageComponentsCompanion data) {
    return MessageComponentRow(
      id: data.id.present ? data.id.value : this.id,
      messageId: data.messageId.present ? data.messageId.value : this.messageId,
      customId: data.customId.present ? data.customId.value : this.customId,
      type: data.type.present ? data.type.value : this.type,
      definition: data.definition.present
          ? data.definition.value
          : this.definition,
      position: data.position.present ? data.position.value : this.position,
      singleUse: data.singleUse.present ? data.singleUse.value : this.singleUse,
      requiredCapability: data.requiredCapability.present
          ? data.requiredCapability.value
          : this.requiredCapability,
      restrictedTo: data.restrictedTo.present
          ? data.restrictedTo.value
          : this.restrictedTo,
      runId: data.runId.present ? data.runId.value : this.runId,
      state: data.state.present ? data.state.value : this.state,
      expiresAt: data.expiresAt.present ? data.expiresAt.value : this.expiresAt,
      usedBy: data.usedBy.present ? data.usedBy.value : this.usedBy,
      usedAt: data.usedAt.present ? data.usedAt.value : this.usedAt,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('MessageComponentRow(')
          ..write('id: $id, ')
          ..write('messageId: $messageId, ')
          ..write('customId: $customId, ')
          ..write('type: $type, ')
          ..write('definition: $definition, ')
          ..write('position: $position, ')
          ..write('singleUse: $singleUse, ')
          ..write('requiredCapability: $requiredCapability, ')
          ..write('restrictedTo: $restrictedTo, ')
          ..write('runId: $runId, ')
          ..write('state: $state, ')
          ..write('expiresAt: $expiresAt, ')
          ..write('usedBy: $usedBy, ')
          ..write('usedAt: $usedAt, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    messageId,
    customId,
    type,
    definition,
    position,
    singleUse,
    requiredCapability,
    restrictedTo,
    runId,
    state,
    expiresAt,
    usedBy,
    usedAt,
    version,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is MessageComponentRow &&
          other.id == this.id &&
          other.messageId == this.messageId &&
          other.customId == this.customId &&
          other.type == this.type &&
          other.definition == this.definition &&
          other.position == this.position &&
          other.singleUse == this.singleUse &&
          other.requiredCapability == this.requiredCapability &&
          other.restrictedTo == this.restrictedTo &&
          other.runId == this.runId &&
          other.state == this.state &&
          other.expiresAt == this.expiresAt &&
          other.usedBy == this.usedBy &&
          other.usedAt == this.usedAt &&
          other.version == this.version);
}

class MessageComponentsCompanion extends UpdateCompanion<MessageComponentRow> {
  final Value<String> id;
  final Value<String> messageId;
  final Value<String> customId;
  final Value<String> type;
  final Value<String> definition;
  final Value<int> position;
  final Value<bool> singleUse;
  final Value<String?> requiredCapability;
  final Value<String> restrictedTo;
  final Value<String?> runId;
  final Value<String> state;
  final Value<DateTime?> expiresAt;
  final Value<String?> usedBy;
  final Value<DateTime?> usedAt;
  final Value<int> version;
  final Value<int> rowid;
  const MessageComponentsCompanion({
    this.id = const Value.absent(),
    this.messageId = const Value.absent(),
    this.customId = const Value.absent(),
    this.type = const Value.absent(),
    this.definition = const Value.absent(),
    this.position = const Value.absent(),
    this.singleUse = const Value.absent(),
    this.requiredCapability = const Value.absent(),
    this.restrictedTo = const Value.absent(),
    this.runId = const Value.absent(),
    this.state = const Value.absent(),
    this.expiresAt = const Value.absent(),
    this.usedBy = const Value.absent(),
    this.usedAt = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  MessageComponentsCompanion.insert({
    required String id,
    required String messageId,
    required String customId,
    required String type,
    required String definition,
    required int position,
    required bool singleUse,
    this.requiredCapability = const Value.absent(),
    required String restrictedTo,
    this.runId = const Value.absent(),
    required String state,
    this.expiresAt = const Value.absent(),
    this.usedBy = const Value.absent(),
    this.usedAt = const Value.absent(),
    required int version,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       messageId = Value(messageId),
       customId = Value(customId),
       type = Value(type),
       definition = Value(definition),
       position = Value(position),
       singleUse = Value(singleUse),
       restrictedTo = Value(restrictedTo),
       state = Value(state),
       version = Value(version);
  static Insertable<MessageComponentRow> custom({
    Expression<String>? id,
    Expression<String>? messageId,
    Expression<String>? customId,
    Expression<String>? type,
    Expression<String>? definition,
    Expression<int>? position,
    Expression<bool>? singleUse,
    Expression<String>? requiredCapability,
    Expression<String>? restrictedTo,
    Expression<String>? runId,
    Expression<String>? state,
    Expression<DateTime>? expiresAt,
    Expression<String>? usedBy,
    Expression<DateTime>? usedAt,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (messageId != null) 'message_id': messageId,
      if (customId != null) 'custom_id': customId,
      if (type != null) 'type': type,
      if (definition != null) 'definition': definition,
      if (position != null) 'position': position,
      if (singleUse != null) 'single_use': singleUse,
      if (requiredCapability != null) 'required_capability': requiredCapability,
      if (restrictedTo != null) 'restricted_to': restrictedTo,
      if (runId != null) 'run_id': runId,
      if (state != null) 'state': state,
      if (expiresAt != null) 'expires_at': expiresAt,
      if (usedBy != null) 'used_by': usedBy,
      if (usedAt != null) 'used_at': usedAt,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  MessageComponentsCompanion copyWith({
    Value<String>? id,
    Value<String>? messageId,
    Value<String>? customId,
    Value<String>? type,
    Value<String>? definition,
    Value<int>? position,
    Value<bool>? singleUse,
    Value<String?>? requiredCapability,
    Value<String>? restrictedTo,
    Value<String?>? runId,
    Value<String>? state,
    Value<DateTime?>? expiresAt,
    Value<String?>? usedBy,
    Value<DateTime?>? usedAt,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return MessageComponentsCompanion(
      id: id ?? this.id,
      messageId: messageId ?? this.messageId,
      customId: customId ?? this.customId,
      type: type ?? this.type,
      definition: definition ?? this.definition,
      position: position ?? this.position,
      singleUse: singleUse ?? this.singleUse,
      requiredCapability: requiredCapability ?? this.requiredCapability,
      restrictedTo: restrictedTo ?? this.restrictedTo,
      runId: runId ?? this.runId,
      state: state ?? this.state,
      expiresAt: expiresAt ?? this.expiresAt,
      usedBy: usedBy ?? this.usedBy,
      usedAt: usedAt ?? this.usedAt,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (messageId.present) {
      map['message_id'] = Variable<String>(messageId.value);
    }
    if (customId.present) {
      map['custom_id'] = Variable<String>(customId.value);
    }
    if (type.present) {
      map['type'] = Variable<String>(type.value);
    }
    if (definition.present) {
      map['definition'] = Variable<String>(definition.value);
    }
    if (position.present) {
      map['position'] = Variable<int>(position.value);
    }
    if (singleUse.present) {
      map['single_use'] = Variable<bool>(singleUse.value);
    }
    if (requiredCapability.present) {
      map['required_capability'] = Variable<String>(requiredCapability.value);
    }
    if (restrictedTo.present) {
      map['restricted_to'] = Variable<String>(restrictedTo.value);
    }
    if (runId.present) {
      map['run_id'] = Variable<String>(runId.value);
    }
    if (state.present) {
      map['state'] = Variable<String>(state.value);
    }
    if (expiresAt.present) {
      map['expires_at'] = Variable<DateTime>(expiresAt.value);
    }
    if (usedBy.present) {
      map['used_by'] = Variable<String>(usedBy.value);
    }
    if (usedAt.present) {
      map['used_at'] = Variable<DateTime>(usedAt.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('MessageComponentsCompanion(')
          ..write('id: $id, ')
          ..write('messageId: $messageId, ')
          ..write('customId: $customId, ')
          ..write('type: $type, ')
          ..write('definition: $definition, ')
          ..write('position: $position, ')
          ..write('singleUse: $singleUse, ')
          ..write('requiredCapability: $requiredCapability, ')
          ..write('restrictedTo: $restrictedTo, ')
          ..write('runId: $runId, ')
          ..write('state: $state, ')
          ..write('expiresAt: $expiresAt, ')
          ..write('usedBy: $usedBy, ')
          ..write('usedAt: $usedAt, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $FilesTable extends Files with TableInfo<$FilesTable, FileRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $FilesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sha256Meta = const VerificationMeta('sha256');
  @override
  late final GeneratedColumn<String> sha256 = GeneratedColumn<String>(
    'sha256',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _sizeBytesMeta = const VerificationMeta(
    'sizeBytes',
  );
  @override
  late final GeneratedColumn<int> sizeBytes = GeneratedColumn<int>(
    'size_bytes',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _mimeTypeMeta = const VerificationMeta(
    'mimeType',
  );
  @override
  late final GeneratedColumn<String> mimeType = GeneratedColumn<String>(
    'mime_type',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _originalNameMeta = const VerificationMeta(
    'originalName',
  );
  @override
  late final GeneratedColumn<String> originalName = GeneratedColumn<String>(
    'original_name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _uploadedByMeta = const VerificationMeta(
    'uploadedBy',
  );
  @override
  late final GeneratedColumn<String> uploadedBy = GeneratedColumn<String>(
    'uploaded_by',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _purposeMeta = const VerificationMeta(
    'purpose',
  );
  @override
  late final GeneratedColumn<String> purpose = GeneratedColumn<String>(
    'purpose',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _scopeChannelIdMeta = const VerificationMeta(
    'scopeChannelId',
  );
  @override
  late final GeneratedColumn<String> scopeChannelId = GeneratedColumn<String>(
    'scope_channel_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _uploadStateMeta = const VerificationMeta(
    'uploadState',
  );
  @override
  late final GeneratedColumn<String> uploadState = GeneratedColumn<String>(
    'upload_state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _scanStatusMeta = const VerificationMeta(
    'scanStatus',
  );
  @override
  late final GeneratedColumn<String> scanStatus = GeneratedColumn<String>(
    'scan_status',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _widthMeta = const VerificationMeta('width');
  @override
  late final GeneratedColumn<int> width = GeneratedColumn<int>(
    'width',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _heightMeta = const VerificationMeta('height');
  @override
  late final GeneratedColumn<int> height = GeneratedColumn<int>(
    'height',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _durationMsMeta = const VerificationMeta(
    'durationMs',
  );
  @override
  late final GeneratedColumn<int> durationMs = GeneratedColumn<int>(
    'duration_ms',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _transcriptStatusMeta = const VerificationMeta(
    'transcriptStatus',
  );
  @override
  late final GeneratedColumn<String> transcriptStatus = GeneratedColumn<String>(
    'transcript_status',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _transcriptLanguageMeta =
      const VerificationMeta('transcriptLanguage');
  @override
  late final GeneratedColumn<String> transcriptLanguage =
      GeneratedColumn<String>(
        'transcript_language',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _transcriptSourceMeta = const VerificationMeta(
    'transcriptSource',
  );
  @override
  late final GeneratedColumn<String> transcriptSource = GeneratedColumn<String>(
    'transcript_source',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _thumbnailsMeta = const VerificationMeta(
    'thumbnails',
  );
  @override
  late final GeneratedColumn<String> thumbnails = GeneratedColumn<String>(
    'thumbnails',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    sha256,
    sizeBytes,
    mimeType,
    originalName,
    uploadedBy,
    purpose,
    scopeChannelId,
    uploadState,
    scanStatus,
    width,
    height,
    durationMs,
    transcriptStatus,
    transcriptLanguage,
    transcriptSource,
    thumbnails,
    createdAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'files';
  @override
  VerificationContext validateIntegrity(
    Insertable<FileRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('sha256')) {
      context.handle(
        _sha256Meta,
        sha256.isAcceptableOrUnknown(data['sha256']!, _sha256Meta),
      );
    }
    if (data.containsKey('size_bytes')) {
      context.handle(
        _sizeBytesMeta,
        sizeBytes.isAcceptableOrUnknown(data['size_bytes']!, _sizeBytesMeta),
      );
    } else if (isInserting) {
      context.missing(_sizeBytesMeta);
    }
    if (data.containsKey('mime_type')) {
      context.handle(
        _mimeTypeMeta,
        mimeType.isAcceptableOrUnknown(data['mime_type']!, _mimeTypeMeta),
      );
    } else if (isInserting) {
      context.missing(_mimeTypeMeta);
    }
    if (data.containsKey('original_name')) {
      context.handle(
        _originalNameMeta,
        originalName.isAcceptableOrUnknown(
          data['original_name']!,
          _originalNameMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_originalNameMeta);
    }
    if (data.containsKey('uploaded_by')) {
      context.handle(
        _uploadedByMeta,
        uploadedBy.isAcceptableOrUnknown(data['uploaded_by']!, _uploadedByMeta),
      );
    } else if (isInserting) {
      context.missing(_uploadedByMeta);
    }
    if (data.containsKey('purpose')) {
      context.handle(
        _purposeMeta,
        purpose.isAcceptableOrUnknown(data['purpose']!, _purposeMeta),
      );
    } else if (isInserting) {
      context.missing(_purposeMeta);
    }
    if (data.containsKey('scope_channel_id')) {
      context.handle(
        _scopeChannelIdMeta,
        scopeChannelId.isAcceptableOrUnknown(
          data['scope_channel_id']!,
          _scopeChannelIdMeta,
        ),
      );
    }
    if (data.containsKey('upload_state')) {
      context.handle(
        _uploadStateMeta,
        uploadState.isAcceptableOrUnknown(
          data['upload_state']!,
          _uploadStateMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_uploadStateMeta);
    }
    if (data.containsKey('scan_status')) {
      context.handle(
        _scanStatusMeta,
        scanStatus.isAcceptableOrUnknown(data['scan_status']!, _scanStatusMeta),
      );
    } else if (isInserting) {
      context.missing(_scanStatusMeta);
    }
    if (data.containsKey('width')) {
      context.handle(
        _widthMeta,
        width.isAcceptableOrUnknown(data['width']!, _widthMeta),
      );
    }
    if (data.containsKey('height')) {
      context.handle(
        _heightMeta,
        height.isAcceptableOrUnknown(data['height']!, _heightMeta),
      );
    }
    if (data.containsKey('duration_ms')) {
      context.handle(
        _durationMsMeta,
        durationMs.isAcceptableOrUnknown(data['duration_ms']!, _durationMsMeta),
      );
    }
    if (data.containsKey('transcript_status')) {
      context.handle(
        _transcriptStatusMeta,
        transcriptStatus.isAcceptableOrUnknown(
          data['transcript_status']!,
          _transcriptStatusMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_transcriptStatusMeta);
    }
    if (data.containsKey('transcript_language')) {
      context.handle(
        _transcriptLanguageMeta,
        transcriptLanguage.isAcceptableOrUnknown(
          data['transcript_language']!,
          _transcriptLanguageMeta,
        ),
      );
    }
    if (data.containsKey('transcript_source')) {
      context.handle(
        _transcriptSourceMeta,
        transcriptSource.isAcceptableOrUnknown(
          data['transcript_source']!,
          _transcriptSourceMeta,
        ),
      );
    }
    if (data.containsKey('thumbnails')) {
      context.handle(
        _thumbnailsMeta,
        thumbnails.isAcceptableOrUnknown(data['thumbnails']!, _thumbnailsMeta),
      );
    } else if (isInserting) {
      context.missing(_thumbnailsMeta);
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  FileRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return FileRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      sha256: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sha256'],
      ),
      sizeBytes: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}size_bytes'],
      )!,
      mimeType: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}mime_type'],
      )!,
      originalName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}original_name'],
      )!,
      uploadedBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}uploaded_by'],
      )!,
      purpose: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}purpose'],
      )!,
      scopeChannelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}scope_channel_id'],
      ),
      uploadState: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}upload_state'],
      )!,
      scanStatus: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}scan_status'],
      )!,
      width: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}width'],
      ),
      height: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}height'],
      ),
      durationMs: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}duration_ms'],
      ),
      transcriptStatus: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}transcript_status'],
      )!,
      transcriptLanguage: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}transcript_language'],
      ),
      transcriptSource: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}transcript_source'],
      ),
      thumbnails: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thumbnails'],
      )!,
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
    );
  }

  @override
  $FilesTable createAlias(String alias) {
    return $FilesTable(attachedDatabase, alias);
  }
}

class FileRow extends DataClass implements Insertable<FileRow> {
  /// 03 `files.id`.
  final String id;

  /// 03 `files.sha256`.
  final String? sha256;

  /// 03 `files.size_bytes`.
  final int sizeBytes;

  /// 03 `files.mime_type`.
  final String mimeType;

  /// 03 `files.original_name`.
  final String originalName;

  /// 03 `files.uploaded_by`.
  final String uploadedBy;

  /// 03 `files.purpose`.
  final String purpose;

  /// 03 `files.scope_channel_id`.
  final String? scopeChannelId;

  /// 03 `files.upload_state`.
  final String uploadState;

  /// 03 `files.scan_status`.
  final String scanStatus;

  /// 03 `files.width`.
  final int? width;

  /// 03 `files.height`.
  final int? height;

  /// 03 `files.duration_ms`.
  final int? durationMs;

  /// 03 `files.transcript_status`.
  final String transcriptStatus;

  /// 03 `files.transcript_language`.
  final String? transcriptLanguage;

  /// 03 `files.transcript_source`.
  final String? transcriptSource;

  /// 03 `file_thumbnails` as a JSON array of the API `Thumbnail`.
  final String thumbnails;

  /// 03 `files.created_at`.
  final DateTime createdAt;
  const FileRow({
    required this.id,
    this.sha256,
    required this.sizeBytes,
    required this.mimeType,
    required this.originalName,
    required this.uploadedBy,
    required this.purpose,
    this.scopeChannelId,
    required this.uploadState,
    required this.scanStatus,
    this.width,
    this.height,
    this.durationMs,
    required this.transcriptStatus,
    this.transcriptLanguage,
    this.transcriptSource,
    required this.thumbnails,
    required this.createdAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    if (!nullToAbsent || sha256 != null) {
      map['sha256'] = Variable<String>(sha256);
    }
    map['size_bytes'] = Variable<int>(sizeBytes);
    map['mime_type'] = Variable<String>(mimeType);
    map['original_name'] = Variable<String>(originalName);
    map['uploaded_by'] = Variable<String>(uploadedBy);
    map['purpose'] = Variable<String>(purpose);
    if (!nullToAbsent || scopeChannelId != null) {
      map['scope_channel_id'] = Variable<String>(scopeChannelId);
    }
    map['upload_state'] = Variable<String>(uploadState);
    map['scan_status'] = Variable<String>(scanStatus);
    if (!nullToAbsent || width != null) {
      map['width'] = Variable<int>(width);
    }
    if (!nullToAbsent || height != null) {
      map['height'] = Variable<int>(height);
    }
    if (!nullToAbsent || durationMs != null) {
      map['duration_ms'] = Variable<int>(durationMs);
    }
    map['transcript_status'] = Variable<String>(transcriptStatus);
    if (!nullToAbsent || transcriptLanguage != null) {
      map['transcript_language'] = Variable<String>(transcriptLanguage);
    }
    if (!nullToAbsent || transcriptSource != null) {
      map['transcript_source'] = Variable<String>(transcriptSource);
    }
    map['thumbnails'] = Variable<String>(thumbnails);
    map['created_at'] = Variable<DateTime>(createdAt);
    return map;
  }

  FilesCompanion toCompanion(bool nullToAbsent) {
    return FilesCompanion(
      id: Value(id),
      sha256: sha256 == null && nullToAbsent
          ? const Value.absent()
          : Value(sha256),
      sizeBytes: Value(sizeBytes),
      mimeType: Value(mimeType),
      originalName: Value(originalName),
      uploadedBy: Value(uploadedBy),
      purpose: Value(purpose),
      scopeChannelId: scopeChannelId == null && nullToAbsent
          ? const Value.absent()
          : Value(scopeChannelId),
      uploadState: Value(uploadState),
      scanStatus: Value(scanStatus),
      width: width == null && nullToAbsent
          ? const Value.absent()
          : Value(width),
      height: height == null && nullToAbsent
          ? const Value.absent()
          : Value(height),
      durationMs: durationMs == null && nullToAbsent
          ? const Value.absent()
          : Value(durationMs),
      transcriptStatus: Value(transcriptStatus),
      transcriptLanguage: transcriptLanguage == null && nullToAbsent
          ? const Value.absent()
          : Value(transcriptLanguage),
      transcriptSource: transcriptSource == null && nullToAbsent
          ? const Value.absent()
          : Value(transcriptSource),
      thumbnails: Value(thumbnails),
      createdAt: Value(createdAt),
    );
  }

  factory FileRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return FileRow(
      id: serializer.fromJson<String>(json['id']),
      sha256: serializer.fromJson<String?>(json['sha256']),
      sizeBytes: serializer.fromJson<int>(json['sizeBytes']),
      mimeType: serializer.fromJson<String>(json['mimeType']),
      originalName: serializer.fromJson<String>(json['originalName']),
      uploadedBy: serializer.fromJson<String>(json['uploadedBy']),
      purpose: serializer.fromJson<String>(json['purpose']),
      scopeChannelId: serializer.fromJson<String?>(json['scopeChannelId']),
      uploadState: serializer.fromJson<String>(json['uploadState']),
      scanStatus: serializer.fromJson<String>(json['scanStatus']),
      width: serializer.fromJson<int?>(json['width']),
      height: serializer.fromJson<int?>(json['height']),
      durationMs: serializer.fromJson<int?>(json['durationMs']),
      transcriptStatus: serializer.fromJson<String>(json['transcriptStatus']),
      transcriptLanguage: serializer.fromJson<String?>(
        json['transcriptLanguage'],
      ),
      transcriptSource: serializer.fromJson<String?>(json['transcriptSource']),
      thumbnails: serializer.fromJson<String>(json['thumbnails']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'sha256': serializer.toJson<String?>(sha256),
      'sizeBytes': serializer.toJson<int>(sizeBytes),
      'mimeType': serializer.toJson<String>(mimeType),
      'originalName': serializer.toJson<String>(originalName),
      'uploadedBy': serializer.toJson<String>(uploadedBy),
      'purpose': serializer.toJson<String>(purpose),
      'scopeChannelId': serializer.toJson<String?>(scopeChannelId),
      'uploadState': serializer.toJson<String>(uploadState),
      'scanStatus': serializer.toJson<String>(scanStatus),
      'width': serializer.toJson<int?>(width),
      'height': serializer.toJson<int?>(height),
      'durationMs': serializer.toJson<int?>(durationMs),
      'transcriptStatus': serializer.toJson<String>(transcriptStatus),
      'transcriptLanguage': serializer.toJson<String?>(transcriptLanguage),
      'transcriptSource': serializer.toJson<String?>(transcriptSource),
      'thumbnails': serializer.toJson<String>(thumbnails),
      'createdAt': serializer.toJson<DateTime>(createdAt),
    };
  }

  FileRow copyWith({
    String? id,
    Value<String?> sha256 = const Value.absent(),
    int? sizeBytes,
    String? mimeType,
    String? originalName,
    String? uploadedBy,
    String? purpose,
    Value<String?> scopeChannelId = const Value.absent(),
    String? uploadState,
    String? scanStatus,
    Value<int?> width = const Value.absent(),
    Value<int?> height = const Value.absent(),
    Value<int?> durationMs = const Value.absent(),
    String? transcriptStatus,
    Value<String?> transcriptLanguage = const Value.absent(),
    Value<String?> transcriptSource = const Value.absent(),
    String? thumbnails,
    DateTime? createdAt,
  }) => FileRow(
    id: id ?? this.id,
    sha256: sha256.present ? sha256.value : this.sha256,
    sizeBytes: sizeBytes ?? this.sizeBytes,
    mimeType: mimeType ?? this.mimeType,
    originalName: originalName ?? this.originalName,
    uploadedBy: uploadedBy ?? this.uploadedBy,
    purpose: purpose ?? this.purpose,
    scopeChannelId: scopeChannelId.present
        ? scopeChannelId.value
        : this.scopeChannelId,
    uploadState: uploadState ?? this.uploadState,
    scanStatus: scanStatus ?? this.scanStatus,
    width: width.present ? width.value : this.width,
    height: height.present ? height.value : this.height,
    durationMs: durationMs.present ? durationMs.value : this.durationMs,
    transcriptStatus: transcriptStatus ?? this.transcriptStatus,
    transcriptLanguage: transcriptLanguage.present
        ? transcriptLanguage.value
        : this.transcriptLanguage,
    transcriptSource: transcriptSource.present
        ? transcriptSource.value
        : this.transcriptSource,
    thumbnails: thumbnails ?? this.thumbnails,
    createdAt: createdAt ?? this.createdAt,
  );
  FileRow copyWithCompanion(FilesCompanion data) {
    return FileRow(
      id: data.id.present ? data.id.value : this.id,
      sha256: data.sha256.present ? data.sha256.value : this.sha256,
      sizeBytes: data.sizeBytes.present ? data.sizeBytes.value : this.sizeBytes,
      mimeType: data.mimeType.present ? data.mimeType.value : this.mimeType,
      originalName: data.originalName.present
          ? data.originalName.value
          : this.originalName,
      uploadedBy: data.uploadedBy.present
          ? data.uploadedBy.value
          : this.uploadedBy,
      purpose: data.purpose.present ? data.purpose.value : this.purpose,
      scopeChannelId: data.scopeChannelId.present
          ? data.scopeChannelId.value
          : this.scopeChannelId,
      uploadState: data.uploadState.present
          ? data.uploadState.value
          : this.uploadState,
      scanStatus: data.scanStatus.present
          ? data.scanStatus.value
          : this.scanStatus,
      width: data.width.present ? data.width.value : this.width,
      height: data.height.present ? data.height.value : this.height,
      durationMs: data.durationMs.present
          ? data.durationMs.value
          : this.durationMs,
      transcriptStatus: data.transcriptStatus.present
          ? data.transcriptStatus.value
          : this.transcriptStatus,
      transcriptLanguage: data.transcriptLanguage.present
          ? data.transcriptLanguage.value
          : this.transcriptLanguage,
      transcriptSource: data.transcriptSource.present
          ? data.transcriptSource.value
          : this.transcriptSource,
      thumbnails: data.thumbnails.present
          ? data.thumbnails.value
          : this.thumbnails,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('FileRow(')
          ..write('id: $id, ')
          ..write('sha256: $sha256, ')
          ..write('sizeBytes: $sizeBytes, ')
          ..write('mimeType: $mimeType, ')
          ..write('originalName: $originalName, ')
          ..write('uploadedBy: $uploadedBy, ')
          ..write('purpose: $purpose, ')
          ..write('scopeChannelId: $scopeChannelId, ')
          ..write('uploadState: $uploadState, ')
          ..write('scanStatus: $scanStatus, ')
          ..write('width: $width, ')
          ..write('height: $height, ')
          ..write('durationMs: $durationMs, ')
          ..write('transcriptStatus: $transcriptStatus, ')
          ..write('transcriptLanguage: $transcriptLanguage, ')
          ..write('transcriptSource: $transcriptSource, ')
          ..write('thumbnails: $thumbnails, ')
          ..write('createdAt: $createdAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    sha256,
    sizeBytes,
    mimeType,
    originalName,
    uploadedBy,
    purpose,
    scopeChannelId,
    uploadState,
    scanStatus,
    width,
    height,
    durationMs,
    transcriptStatus,
    transcriptLanguage,
    transcriptSource,
    thumbnails,
    createdAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is FileRow &&
          other.id == this.id &&
          other.sha256 == this.sha256 &&
          other.sizeBytes == this.sizeBytes &&
          other.mimeType == this.mimeType &&
          other.originalName == this.originalName &&
          other.uploadedBy == this.uploadedBy &&
          other.purpose == this.purpose &&
          other.scopeChannelId == this.scopeChannelId &&
          other.uploadState == this.uploadState &&
          other.scanStatus == this.scanStatus &&
          other.width == this.width &&
          other.height == this.height &&
          other.durationMs == this.durationMs &&
          other.transcriptStatus == this.transcriptStatus &&
          other.transcriptLanguage == this.transcriptLanguage &&
          other.transcriptSource == this.transcriptSource &&
          other.thumbnails == this.thumbnails &&
          other.createdAt == this.createdAt);
}

class FilesCompanion extends UpdateCompanion<FileRow> {
  final Value<String> id;
  final Value<String?> sha256;
  final Value<int> sizeBytes;
  final Value<String> mimeType;
  final Value<String> originalName;
  final Value<String> uploadedBy;
  final Value<String> purpose;
  final Value<String?> scopeChannelId;
  final Value<String> uploadState;
  final Value<String> scanStatus;
  final Value<int?> width;
  final Value<int?> height;
  final Value<int?> durationMs;
  final Value<String> transcriptStatus;
  final Value<String?> transcriptLanguage;
  final Value<String?> transcriptSource;
  final Value<String> thumbnails;
  final Value<DateTime> createdAt;
  final Value<int> rowid;
  const FilesCompanion({
    this.id = const Value.absent(),
    this.sha256 = const Value.absent(),
    this.sizeBytes = const Value.absent(),
    this.mimeType = const Value.absent(),
    this.originalName = const Value.absent(),
    this.uploadedBy = const Value.absent(),
    this.purpose = const Value.absent(),
    this.scopeChannelId = const Value.absent(),
    this.uploadState = const Value.absent(),
    this.scanStatus = const Value.absent(),
    this.width = const Value.absent(),
    this.height = const Value.absent(),
    this.durationMs = const Value.absent(),
    this.transcriptStatus = const Value.absent(),
    this.transcriptLanguage = const Value.absent(),
    this.transcriptSource = const Value.absent(),
    this.thumbnails = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  FilesCompanion.insert({
    required String id,
    this.sha256 = const Value.absent(),
    required int sizeBytes,
    required String mimeType,
    required String originalName,
    required String uploadedBy,
    required String purpose,
    this.scopeChannelId = const Value.absent(),
    required String uploadState,
    required String scanStatus,
    this.width = const Value.absent(),
    this.height = const Value.absent(),
    this.durationMs = const Value.absent(),
    required String transcriptStatus,
    this.transcriptLanguage = const Value.absent(),
    this.transcriptSource = const Value.absent(),
    required String thumbnails,
    required DateTime createdAt,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       sizeBytes = Value(sizeBytes),
       mimeType = Value(mimeType),
       originalName = Value(originalName),
       uploadedBy = Value(uploadedBy),
       purpose = Value(purpose),
       uploadState = Value(uploadState),
       scanStatus = Value(scanStatus),
       transcriptStatus = Value(transcriptStatus),
       thumbnails = Value(thumbnails),
       createdAt = Value(createdAt);
  static Insertable<FileRow> custom({
    Expression<String>? id,
    Expression<String>? sha256,
    Expression<int>? sizeBytes,
    Expression<String>? mimeType,
    Expression<String>? originalName,
    Expression<String>? uploadedBy,
    Expression<String>? purpose,
    Expression<String>? scopeChannelId,
    Expression<String>? uploadState,
    Expression<String>? scanStatus,
    Expression<int>? width,
    Expression<int>? height,
    Expression<int>? durationMs,
    Expression<String>? transcriptStatus,
    Expression<String>? transcriptLanguage,
    Expression<String>? transcriptSource,
    Expression<String>? thumbnails,
    Expression<DateTime>? createdAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (sha256 != null) 'sha256': sha256,
      if (sizeBytes != null) 'size_bytes': sizeBytes,
      if (mimeType != null) 'mime_type': mimeType,
      if (originalName != null) 'original_name': originalName,
      if (uploadedBy != null) 'uploaded_by': uploadedBy,
      if (purpose != null) 'purpose': purpose,
      if (scopeChannelId != null) 'scope_channel_id': scopeChannelId,
      if (uploadState != null) 'upload_state': uploadState,
      if (scanStatus != null) 'scan_status': scanStatus,
      if (width != null) 'width': width,
      if (height != null) 'height': height,
      if (durationMs != null) 'duration_ms': durationMs,
      if (transcriptStatus != null) 'transcript_status': transcriptStatus,
      if (transcriptLanguage != null) 'transcript_language': transcriptLanguage,
      if (transcriptSource != null) 'transcript_source': transcriptSource,
      if (thumbnails != null) 'thumbnails': thumbnails,
      if (createdAt != null) 'created_at': createdAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  FilesCompanion copyWith({
    Value<String>? id,
    Value<String?>? sha256,
    Value<int>? sizeBytes,
    Value<String>? mimeType,
    Value<String>? originalName,
    Value<String>? uploadedBy,
    Value<String>? purpose,
    Value<String?>? scopeChannelId,
    Value<String>? uploadState,
    Value<String>? scanStatus,
    Value<int?>? width,
    Value<int?>? height,
    Value<int?>? durationMs,
    Value<String>? transcriptStatus,
    Value<String?>? transcriptLanguage,
    Value<String?>? transcriptSource,
    Value<String>? thumbnails,
    Value<DateTime>? createdAt,
    Value<int>? rowid,
  }) {
    return FilesCompanion(
      id: id ?? this.id,
      sha256: sha256 ?? this.sha256,
      sizeBytes: sizeBytes ?? this.sizeBytes,
      mimeType: mimeType ?? this.mimeType,
      originalName: originalName ?? this.originalName,
      uploadedBy: uploadedBy ?? this.uploadedBy,
      purpose: purpose ?? this.purpose,
      scopeChannelId: scopeChannelId ?? this.scopeChannelId,
      uploadState: uploadState ?? this.uploadState,
      scanStatus: scanStatus ?? this.scanStatus,
      width: width ?? this.width,
      height: height ?? this.height,
      durationMs: durationMs ?? this.durationMs,
      transcriptStatus: transcriptStatus ?? this.transcriptStatus,
      transcriptLanguage: transcriptLanguage ?? this.transcriptLanguage,
      transcriptSource: transcriptSource ?? this.transcriptSource,
      thumbnails: thumbnails ?? this.thumbnails,
      createdAt: createdAt ?? this.createdAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (sha256.present) {
      map['sha256'] = Variable<String>(sha256.value);
    }
    if (sizeBytes.present) {
      map['size_bytes'] = Variable<int>(sizeBytes.value);
    }
    if (mimeType.present) {
      map['mime_type'] = Variable<String>(mimeType.value);
    }
    if (originalName.present) {
      map['original_name'] = Variable<String>(originalName.value);
    }
    if (uploadedBy.present) {
      map['uploaded_by'] = Variable<String>(uploadedBy.value);
    }
    if (purpose.present) {
      map['purpose'] = Variable<String>(purpose.value);
    }
    if (scopeChannelId.present) {
      map['scope_channel_id'] = Variable<String>(scopeChannelId.value);
    }
    if (uploadState.present) {
      map['upload_state'] = Variable<String>(uploadState.value);
    }
    if (scanStatus.present) {
      map['scan_status'] = Variable<String>(scanStatus.value);
    }
    if (width.present) {
      map['width'] = Variable<int>(width.value);
    }
    if (height.present) {
      map['height'] = Variable<int>(height.value);
    }
    if (durationMs.present) {
      map['duration_ms'] = Variable<int>(durationMs.value);
    }
    if (transcriptStatus.present) {
      map['transcript_status'] = Variable<String>(transcriptStatus.value);
    }
    if (transcriptLanguage.present) {
      map['transcript_language'] = Variable<String>(transcriptLanguage.value);
    }
    if (transcriptSource.present) {
      map['transcript_source'] = Variable<String>(transcriptSource.value);
    }
    if (thumbnails.present) {
      map['thumbnails'] = Variable<String>(thumbnails.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('FilesCompanion(')
          ..write('id: $id, ')
          ..write('sha256: $sha256, ')
          ..write('sizeBytes: $sizeBytes, ')
          ..write('mimeType: $mimeType, ')
          ..write('originalName: $originalName, ')
          ..write('uploadedBy: $uploadedBy, ')
          ..write('purpose: $purpose, ')
          ..write('scopeChannelId: $scopeChannelId, ')
          ..write('uploadState: $uploadState, ')
          ..write('scanStatus: $scanStatus, ')
          ..write('width: $width, ')
          ..write('height: $height, ')
          ..write('durationMs: $durationMs, ')
          ..write('transcriptStatus: $transcriptStatus, ')
          ..write('transcriptLanguage: $transcriptLanguage, ')
          ..write('transcriptSource: $transcriptSource, ')
          ..write('thumbnails: $thumbnails, ')
          ..write('createdAt: $createdAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $MessageAttachmentsTable extends MessageAttachments
    with TableInfo<$MessageAttachmentsTable, MessageAttachmentRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $MessageAttachmentsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _messageIdMeta = const VerificationMeta(
    'messageId',
  );
  @override
  late final GeneratedColumn<String> messageId = GeneratedColumn<String>(
    'message_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _fileIdMeta = const VerificationMeta('fileId');
  @override
  late final GeneratedColumn<String> fileId = GeneratedColumn<String>(
    'file_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _positionMeta = const VerificationMeta(
    'position',
  );
  @override
  late final GeneratedColumn<int> position = GeneratedColumn<int>(
    'position',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    messageId,
    fileId,
    position,
    threadId,
    channelId,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'message_attachments';
  @override
  VerificationContext validateIntegrity(
    Insertable<MessageAttachmentRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('message_id')) {
      context.handle(
        _messageIdMeta,
        messageId.isAcceptableOrUnknown(data['message_id']!, _messageIdMeta),
      );
    } else if (isInserting) {
      context.missing(_messageIdMeta);
    }
    if (data.containsKey('file_id')) {
      context.handle(
        _fileIdMeta,
        fileId.isAcceptableOrUnknown(data['file_id']!, _fileIdMeta),
      );
    } else if (isInserting) {
      context.missing(_fileIdMeta);
    }
    if (data.containsKey('position')) {
      context.handle(
        _positionMeta,
        position.isAcceptableOrUnknown(data['position']!, _positionMeta),
      );
    } else if (isInserting) {
      context.missing(_positionMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {messageId, fileId};
  @override
  MessageAttachmentRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return MessageAttachmentRow(
      messageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}message_id'],
      )!,
      fileId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}file_id'],
      )!,
      position: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}position'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
    );
  }

  @override
  $MessageAttachmentsTable createAlias(String alias) {
    return $MessageAttachmentsTable(attachedDatabase, alias);
  }
}

class MessageAttachmentRow extends DataClass
    implements Insertable<MessageAttachmentRow> {
  /// 03 `message_attachments.message_id`.
  final String messageId;

  /// 03 `message_attachments.file_id`.
  final String fileId;

  /// 03 `message_attachments.position`.
  final int position;

  /// 03 `message_attachments.thread_id`.
  final String threadId;

  /// 03 `message_attachments.channel_id`.
  final String channelId;
  const MessageAttachmentRow({
    required this.messageId,
    required this.fileId,
    required this.position,
    required this.threadId,
    required this.channelId,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['message_id'] = Variable<String>(messageId);
    map['file_id'] = Variable<String>(fileId);
    map['position'] = Variable<int>(position);
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    return map;
  }

  MessageAttachmentsCompanion toCompanion(bool nullToAbsent) {
    return MessageAttachmentsCompanion(
      messageId: Value(messageId),
      fileId: Value(fileId),
      position: Value(position),
      threadId: Value(threadId),
      channelId: Value(channelId),
    );
  }

  factory MessageAttachmentRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return MessageAttachmentRow(
      messageId: serializer.fromJson<String>(json['messageId']),
      fileId: serializer.fromJson<String>(json['fileId']),
      position: serializer.fromJson<int>(json['position']),
      threadId: serializer.fromJson<String>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'messageId': serializer.toJson<String>(messageId),
      'fileId': serializer.toJson<String>(fileId),
      'position': serializer.toJson<int>(position),
      'threadId': serializer.toJson<String>(threadId),
      'channelId': serializer.toJson<String>(channelId),
    };
  }

  MessageAttachmentRow copyWith({
    String? messageId,
    String? fileId,
    int? position,
    String? threadId,
    String? channelId,
  }) => MessageAttachmentRow(
    messageId: messageId ?? this.messageId,
    fileId: fileId ?? this.fileId,
    position: position ?? this.position,
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
  );
  MessageAttachmentRow copyWithCompanion(MessageAttachmentsCompanion data) {
    return MessageAttachmentRow(
      messageId: data.messageId.present ? data.messageId.value : this.messageId,
      fileId: data.fileId.present ? data.fileId.value : this.fileId,
      position: data.position.present ? data.position.value : this.position,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('MessageAttachmentRow(')
          ..write('messageId: $messageId, ')
          ..write('fileId: $fileId, ')
          ..write('position: $position, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(messageId, fileId, position, threadId, channelId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is MessageAttachmentRow &&
          other.messageId == this.messageId &&
          other.fileId == this.fileId &&
          other.position == this.position &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId);
}

class MessageAttachmentsCompanion
    extends UpdateCompanion<MessageAttachmentRow> {
  final Value<String> messageId;
  final Value<String> fileId;
  final Value<int> position;
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<int> rowid;
  const MessageAttachmentsCompanion({
    this.messageId = const Value.absent(),
    this.fileId = const Value.absent(),
    this.position = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  MessageAttachmentsCompanion.insert({
    required String messageId,
    required String fileId,
    required int position,
    required String threadId,
    required String channelId,
    this.rowid = const Value.absent(),
  }) : messageId = Value(messageId),
       fileId = Value(fileId),
       position = Value(position),
       threadId = Value(threadId),
       channelId = Value(channelId);
  static Insertable<MessageAttachmentRow> custom({
    Expression<String>? messageId,
    Expression<String>? fileId,
    Expression<int>? position,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (messageId != null) 'message_id': messageId,
      if (fileId != null) 'file_id': fileId,
      if (position != null) 'position': position,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (rowid != null) 'rowid': rowid,
    });
  }

  MessageAttachmentsCompanion copyWith({
    Value<String>? messageId,
    Value<String>? fileId,
    Value<int>? position,
    Value<String>? threadId,
    Value<String>? channelId,
    Value<int>? rowid,
  }) {
    return MessageAttachmentsCompanion(
      messageId: messageId ?? this.messageId,
      fileId: fileId ?? this.fileId,
      position: position ?? this.position,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (messageId.present) {
      map['message_id'] = Variable<String>(messageId.value);
    }
    if (fileId.present) {
      map['file_id'] = Variable<String>(fileId.value);
    }
    if (position.present) {
      map['position'] = Variable<int>(position.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('MessageAttachmentsCompanion(')
          ..write('messageId: $messageId, ')
          ..write('fileId: $fileId, ')
          ..write('position: $position, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $RunsTable extends Runs with TableInfo<$RunsTable, RunRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $RunsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _agentIdMeta = const VerificationMeta(
    'agentId',
  );
  @override
  late final GeneratedColumn<String> agentId = GeneratedColumn<String>(
    'agent_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _triggeredByMeta = const VerificationMeta(
    'triggeredBy',
  );
  @override
  late final GeneratedColumn<String> triggeredBy = GeneratedColumn<String>(
    'triggered_by',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateMeta = const VerificationMeta('state');
  @override
  late final GeneratedColumn<String> state = GeneratedColumn<String>(
    'state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateReasonMeta = const VerificationMeta(
    'stateReason',
  );
  @override
  late final GeneratedColumn<String> stateReason = GeneratedColumn<String>(
    'state_reason',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _billingModeExpectedMeta =
      const VerificationMeta('billingModeExpected');
  @override
  late final GeneratedColumn<String> billingModeExpected =
      GeneratedColumn<String>(
        'billing_mode_expected',
        aliasedName,
        false,
        type: DriftSqlType.string,
        requiredDuringInsert: true,
      );
  static const VerificationMeta _billingModeUsedMeta = const VerificationMeta(
    'billingModeUsed',
  );
  @override
  late final GeneratedColumn<String> billingModeUsed = GeneratedColumn<String>(
    'billing_mode_used',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _statusLineMeta = const VerificationMeta(
    'statusLine',
  );
  @override
  late final GeneratedColumn<String> statusLine = GeneratedColumn<String>(
    'status_line',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _summaryMeta = const VerificationMeta(
    'summary',
  );
  @override
  late final GeneratedColumn<String> summary = GeneratedColumn<String>(
    'summary',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _costMicrosMeta = const VerificationMeta(
    'costMicros',
  );
  @override
  late final GeneratedColumn<int> costMicros = GeneratedColumn<int>(
    'cost_micros',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _currencyMeta = const VerificationMeta(
    'currency',
  );
  @override
  late final GeneratedColumn<String> currency = GeneratedColumn<String>(
    'currency',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _costIsEstimateMeta = const VerificationMeta(
    'costIsEstimate',
  );
  @override
  late final GeneratedColumn<bool> costIsEstimate = GeneratedColumn<bool>(
    'cost_is_estimate',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("cost_is_estimate" IN (0, 1))',
    ),
  );
  static const VerificationMeta _stepCountMeta = const VerificationMeta(
    'stepCount',
  );
  @override
  late final GeneratedColumn<int> stepCount = GeneratedColumn<int>(
    'step_count',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _durationMsMeta = const VerificationMeta(
    'durationMs',
  );
  @override
  late final GeneratedColumn<int> durationMs = GeneratedColumn<int>(
    'duration_ms',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _queuedAtMeta = const VerificationMeta(
    'queuedAt',
  );
  @override
  late final GeneratedColumn<DateTime> queuedAt = GeneratedColumn<DateTime>(
    'queued_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _startedAtMeta = const VerificationMeta(
    'startedAt',
  );
  @override
  late final GeneratedColumn<DateTime> startedAt = GeneratedColumn<DateTime>(
    'started_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _finishedAtMeta = const VerificationMeta(
    'finishedAt',
  );
  @override
  late final GeneratedColumn<DateTime> finishedAt = GeneratedColumn<DateTime>(
    'finished_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    threadId,
    channelId,
    agentId,
    triggeredBy,
    state,
    stateReason,
    version,
    billingModeExpected,
    billingModeUsed,
    statusLine,
    summary,
    costMicros,
    currency,
    costIsEstimate,
    stepCount,
    durationMs,
    queuedAt,
    startedAt,
    finishedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'runs';
  @override
  VerificationContext validateIntegrity(
    Insertable<RunRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('agent_id')) {
      context.handle(
        _agentIdMeta,
        agentId.isAcceptableOrUnknown(data['agent_id']!, _agentIdMeta),
      );
    } else if (isInserting) {
      context.missing(_agentIdMeta);
    }
    if (data.containsKey('triggered_by')) {
      context.handle(
        _triggeredByMeta,
        triggeredBy.isAcceptableOrUnknown(
          data['triggered_by']!,
          _triggeredByMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_triggeredByMeta);
    }
    if (data.containsKey('state')) {
      context.handle(
        _stateMeta,
        state.isAcceptableOrUnknown(data['state']!, _stateMeta),
      );
    } else if (isInserting) {
      context.missing(_stateMeta);
    }
    if (data.containsKey('state_reason')) {
      context.handle(
        _stateReasonMeta,
        stateReason.isAcceptableOrUnknown(
          data['state_reason']!,
          _stateReasonMeta,
        ),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('billing_mode_expected')) {
      context.handle(
        _billingModeExpectedMeta,
        billingModeExpected.isAcceptableOrUnknown(
          data['billing_mode_expected']!,
          _billingModeExpectedMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_billingModeExpectedMeta);
    }
    if (data.containsKey('billing_mode_used')) {
      context.handle(
        _billingModeUsedMeta,
        billingModeUsed.isAcceptableOrUnknown(
          data['billing_mode_used']!,
          _billingModeUsedMeta,
        ),
      );
    }
    if (data.containsKey('status_line')) {
      context.handle(
        _statusLineMeta,
        statusLine.isAcceptableOrUnknown(data['status_line']!, _statusLineMeta),
      );
    }
    if (data.containsKey('summary')) {
      context.handle(
        _summaryMeta,
        summary.isAcceptableOrUnknown(data['summary']!, _summaryMeta),
      );
    }
    if (data.containsKey('cost_micros')) {
      context.handle(
        _costMicrosMeta,
        costMicros.isAcceptableOrUnknown(data['cost_micros']!, _costMicrosMeta),
      );
    } else if (isInserting) {
      context.missing(_costMicrosMeta);
    }
    if (data.containsKey('currency')) {
      context.handle(
        _currencyMeta,
        currency.isAcceptableOrUnknown(data['currency']!, _currencyMeta),
      );
    } else if (isInserting) {
      context.missing(_currencyMeta);
    }
    if (data.containsKey('cost_is_estimate')) {
      context.handle(
        _costIsEstimateMeta,
        costIsEstimate.isAcceptableOrUnknown(
          data['cost_is_estimate']!,
          _costIsEstimateMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_costIsEstimateMeta);
    }
    if (data.containsKey('step_count')) {
      context.handle(
        _stepCountMeta,
        stepCount.isAcceptableOrUnknown(data['step_count']!, _stepCountMeta),
      );
    } else if (isInserting) {
      context.missing(_stepCountMeta);
    }
    if (data.containsKey('duration_ms')) {
      context.handle(
        _durationMsMeta,
        durationMs.isAcceptableOrUnknown(data['duration_ms']!, _durationMsMeta),
      );
    }
    if (data.containsKey('queued_at')) {
      context.handle(
        _queuedAtMeta,
        queuedAt.isAcceptableOrUnknown(data['queued_at']!, _queuedAtMeta),
      );
    } else if (isInserting) {
      context.missing(_queuedAtMeta);
    }
    if (data.containsKey('started_at')) {
      context.handle(
        _startedAtMeta,
        startedAt.isAcceptableOrUnknown(data['started_at']!, _startedAtMeta),
      );
    }
    if (data.containsKey('finished_at')) {
      context.handle(
        _finishedAtMeta,
        finishedAt.isAcceptableOrUnknown(data['finished_at']!, _finishedAtMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  RunRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return RunRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      agentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}agent_id'],
      )!,
      triggeredBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}triggered_by'],
      )!,
      state: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state'],
      )!,
      stateReason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state_reason'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      billingModeExpected: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}billing_mode_expected'],
      )!,
      billingModeUsed: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}billing_mode_used'],
      ),
      statusLine: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}status_line'],
      ),
      summary: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}summary'],
      ),
      costMicros: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}cost_micros'],
      )!,
      currency: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}currency'],
      )!,
      costIsEstimate: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}cost_is_estimate'],
      )!,
      stepCount: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}step_count'],
      )!,
      durationMs: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}duration_ms'],
      ),
      queuedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}queued_at'],
      )!,
      startedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}started_at'],
      ),
      finishedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}finished_at'],
      ),
    );
  }

  @override
  $RunsTable createAlias(String alias) {
    return $RunsTable(attachedDatabase, alias);
  }
}

class RunRow extends DataClass implements Insertable<RunRow> {
  /// 03 `runs.id`.
  final String id;

  /// 03 `runs.thread_id`.
  final String threadId;

  /// API `RunSummary.channel_id`.
  final String channelId;

  /// 03 `runs.agent_id`.
  final String agentId;

  /// 03 `runs.triggered_by`.
  final String triggeredBy;

  /// 03 `runs.state`.
  final String state;

  /// 03 `runs.state_reason`.
  final String? stateReason;

  /// 03 `runs.version`.
  final int version;

  /// 03 `runs.billing_mode_expected`.
  final String billingModeExpected;

  /// 03 `runs.billing_mode_used`.
  final String? billingModeUsed;

  /// 03 `runs.status_line`.
  final String? statusLine;

  /// 03 `runs.summary`.
  final String? summary;

  /// 03 `runs.cost_micros`.
  final int costMicros;

  /// 03 `runs.currency`.
  final String currency;

  /// 03 `runs.cost_is_estimate`.
  final bool costIsEstimate;

  /// API `RunSummary.step_count`.
  final int stepCount;

  /// 03 `runs.duration_ms`.
  final int? durationMs;

  /// 03 `runs.queued_at`.
  final DateTime queuedAt;

  /// 03 `runs.started_at`.
  final DateTime? startedAt;

  /// 03 `runs.finished_at`.
  final DateTime? finishedAt;
  const RunRow({
    required this.id,
    required this.threadId,
    required this.channelId,
    required this.agentId,
    required this.triggeredBy,
    required this.state,
    this.stateReason,
    required this.version,
    required this.billingModeExpected,
    this.billingModeUsed,
    this.statusLine,
    this.summary,
    required this.costMicros,
    required this.currency,
    required this.costIsEstimate,
    required this.stepCount,
    this.durationMs,
    required this.queuedAt,
    this.startedAt,
    this.finishedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    map['agent_id'] = Variable<String>(agentId);
    map['triggered_by'] = Variable<String>(triggeredBy);
    map['state'] = Variable<String>(state);
    if (!nullToAbsent || stateReason != null) {
      map['state_reason'] = Variable<String>(stateReason);
    }
    map['version'] = Variable<int>(version);
    map['billing_mode_expected'] = Variable<String>(billingModeExpected);
    if (!nullToAbsent || billingModeUsed != null) {
      map['billing_mode_used'] = Variable<String>(billingModeUsed);
    }
    if (!nullToAbsent || statusLine != null) {
      map['status_line'] = Variable<String>(statusLine);
    }
    if (!nullToAbsent || summary != null) {
      map['summary'] = Variable<String>(summary);
    }
    map['cost_micros'] = Variable<int>(costMicros);
    map['currency'] = Variable<String>(currency);
    map['cost_is_estimate'] = Variable<bool>(costIsEstimate);
    map['step_count'] = Variable<int>(stepCount);
    if (!nullToAbsent || durationMs != null) {
      map['duration_ms'] = Variable<int>(durationMs);
    }
    map['queued_at'] = Variable<DateTime>(queuedAt);
    if (!nullToAbsent || startedAt != null) {
      map['started_at'] = Variable<DateTime>(startedAt);
    }
    if (!nullToAbsent || finishedAt != null) {
      map['finished_at'] = Variable<DateTime>(finishedAt);
    }
    return map;
  }

  RunsCompanion toCompanion(bool nullToAbsent) {
    return RunsCompanion(
      id: Value(id),
      threadId: Value(threadId),
      channelId: Value(channelId),
      agentId: Value(agentId),
      triggeredBy: Value(triggeredBy),
      state: Value(state),
      stateReason: stateReason == null && nullToAbsent
          ? const Value.absent()
          : Value(stateReason),
      version: Value(version),
      billingModeExpected: Value(billingModeExpected),
      billingModeUsed: billingModeUsed == null && nullToAbsent
          ? const Value.absent()
          : Value(billingModeUsed),
      statusLine: statusLine == null && nullToAbsent
          ? const Value.absent()
          : Value(statusLine),
      summary: summary == null && nullToAbsent
          ? const Value.absent()
          : Value(summary),
      costMicros: Value(costMicros),
      currency: Value(currency),
      costIsEstimate: Value(costIsEstimate),
      stepCount: Value(stepCount),
      durationMs: durationMs == null && nullToAbsent
          ? const Value.absent()
          : Value(durationMs),
      queuedAt: Value(queuedAt),
      startedAt: startedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(startedAt),
      finishedAt: finishedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(finishedAt),
    );
  }

  factory RunRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return RunRow(
      id: serializer.fromJson<String>(json['id']),
      threadId: serializer.fromJson<String>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
      agentId: serializer.fromJson<String>(json['agentId']),
      triggeredBy: serializer.fromJson<String>(json['triggeredBy']),
      state: serializer.fromJson<String>(json['state']),
      stateReason: serializer.fromJson<String?>(json['stateReason']),
      version: serializer.fromJson<int>(json['version']),
      billingModeExpected: serializer.fromJson<String>(
        json['billingModeExpected'],
      ),
      billingModeUsed: serializer.fromJson<String?>(json['billingModeUsed']),
      statusLine: serializer.fromJson<String?>(json['statusLine']),
      summary: serializer.fromJson<String?>(json['summary']),
      costMicros: serializer.fromJson<int>(json['costMicros']),
      currency: serializer.fromJson<String>(json['currency']),
      costIsEstimate: serializer.fromJson<bool>(json['costIsEstimate']),
      stepCount: serializer.fromJson<int>(json['stepCount']),
      durationMs: serializer.fromJson<int?>(json['durationMs']),
      queuedAt: serializer.fromJson<DateTime>(json['queuedAt']),
      startedAt: serializer.fromJson<DateTime?>(json['startedAt']),
      finishedAt: serializer.fromJson<DateTime?>(json['finishedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'threadId': serializer.toJson<String>(threadId),
      'channelId': serializer.toJson<String>(channelId),
      'agentId': serializer.toJson<String>(agentId),
      'triggeredBy': serializer.toJson<String>(triggeredBy),
      'state': serializer.toJson<String>(state),
      'stateReason': serializer.toJson<String?>(stateReason),
      'version': serializer.toJson<int>(version),
      'billingModeExpected': serializer.toJson<String>(billingModeExpected),
      'billingModeUsed': serializer.toJson<String?>(billingModeUsed),
      'statusLine': serializer.toJson<String?>(statusLine),
      'summary': serializer.toJson<String?>(summary),
      'costMicros': serializer.toJson<int>(costMicros),
      'currency': serializer.toJson<String>(currency),
      'costIsEstimate': serializer.toJson<bool>(costIsEstimate),
      'stepCount': serializer.toJson<int>(stepCount),
      'durationMs': serializer.toJson<int?>(durationMs),
      'queuedAt': serializer.toJson<DateTime>(queuedAt),
      'startedAt': serializer.toJson<DateTime?>(startedAt),
      'finishedAt': serializer.toJson<DateTime?>(finishedAt),
    };
  }

  RunRow copyWith({
    String? id,
    String? threadId,
    String? channelId,
    String? agentId,
    String? triggeredBy,
    String? state,
    Value<String?> stateReason = const Value.absent(),
    int? version,
    String? billingModeExpected,
    Value<String?> billingModeUsed = const Value.absent(),
    Value<String?> statusLine = const Value.absent(),
    Value<String?> summary = const Value.absent(),
    int? costMicros,
    String? currency,
    bool? costIsEstimate,
    int? stepCount,
    Value<int?> durationMs = const Value.absent(),
    DateTime? queuedAt,
    Value<DateTime?> startedAt = const Value.absent(),
    Value<DateTime?> finishedAt = const Value.absent(),
  }) => RunRow(
    id: id ?? this.id,
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
    agentId: agentId ?? this.agentId,
    triggeredBy: triggeredBy ?? this.triggeredBy,
    state: state ?? this.state,
    stateReason: stateReason.present ? stateReason.value : this.stateReason,
    version: version ?? this.version,
    billingModeExpected: billingModeExpected ?? this.billingModeExpected,
    billingModeUsed: billingModeUsed.present
        ? billingModeUsed.value
        : this.billingModeUsed,
    statusLine: statusLine.present ? statusLine.value : this.statusLine,
    summary: summary.present ? summary.value : this.summary,
    costMicros: costMicros ?? this.costMicros,
    currency: currency ?? this.currency,
    costIsEstimate: costIsEstimate ?? this.costIsEstimate,
    stepCount: stepCount ?? this.stepCount,
    durationMs: durationMs.present ? durationMs.value : this.durationMs,
    queuedAt: queuedAt ?? this.queuedAt,
    startedAt: startedAt.present ? startedAt.value : this.startedAt,
    finishedAt: finishedAt.present ? finishedAt.value : this.finishedAt,
  );
  RunRow copyWithCompanion(RunsCompanion data) {
    return RunRow(
      id: data.id.present ? data.id.value : this.id,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      agentId: data.agentId.present ? data.agentId.value : this.agentId,
      triggeredBy: data.triggeredBy.present
          ? data.triggeredBy.value
          : this.triggeredBy,
      state: data.state.present ? data.state.value : this.state,
      stateReason: data.stateReason.present
          ? data.stateReason.value
          : this.stateReason,
      version: data.version.present ? data.version.value : this.version,
      billingModeExpected: data.billingModeExpected.present
          ? data.billingModeExpected.value
          : this.billingModeExpected,
      billingModeUsed: data.billingModeUsed.present
          ? data.billingModeUsed.value
          : this.billingModeUsed,
      statusLine: data.statusLine.present
          ? data.statusLine.value
          : this.statusLine,
      summary: data.summary.present ? data.summary.value : this.summary,
      costMicros: data.costMicros.present
          ? data.costMicros.value
          : this.costMicros,
      currency: data.currency.present ? data.currency.value : this.currency,
      costIsEstimate: data.costIsEstimate.present
          ? data.costIsEstimate.value
          : this.costIsEstimate,
      stepCount: data.stepCount.present ? data.stepCount.value : this.stepCount,
      durationMs: data.durationMs.present
          ? data.durationMs.value
          : this.durationMs,
      queuedAt: data.queuedAt.present ? data.queuedAt.value : this.queuedAt,
      startedAt: data.startedAt.present ? data.startedAt.value : this.startedAt,
      finishedAt: data.finishedAt.present
          ? data.finishedAt.value
          : this.finishedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('RunRow(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('agentId: $agentId, ')
          ..write('triggeredBy: $triggeredBy, ')
          ..write('state: $state, ')
          ..write('stateReason: $stateReason, ')
          ..write('version: $version, ')
          ..write('billingModeExpected: $billingModeExpected, ')
          ..write('billingModeUsed: $billingModeUsed, ')
          ..write('statusLine: $statusLine, ')
          ..write('summary: $summary, ')
          ..write('costMicros: $costMicros, ')
          ..write('currency: $currency, ')
          ..write('costIsEstimate: $costIsEstimate, ')
          ..write('stepCount: $stepCount, ')
          ..write('durationMs: $durationMs, ')
          ..write('queuedAt: $queuedAt, ')
          ..write('startedAt: $startedAt, ')
          ..write('finishedAt: $finishedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    threadId,
    channelId,
    agentId,
    triggeredBy,
    state,
    stateReason,
    version,
    billingModeExpected,
    billingModeUsed,
    statusLine,
    summary,
    costMicros,
    currency,
    costIsEstimate,
    stepCount,
    durationMs,
    queuedAt,
    startedAt,
    finishedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is RunRow &&
          other.id == this.id &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.agentId == this.agentId &&
          other.triggeredBy == this.triggeredBy &&
          other.state == this.state &&
          other.stateReason == this.stateReason &&
          other.version == this.version &&
          other.billingModeExpected == this.billingModeExpected &&
          other.billingModeUsed == this.billingModeUsed &&
          other.statusLine == this.statusLine &&
          other.summary == this.summary &&
          other.costMicros == this.costMicros &&
          other.currency == this.currency &&
          other.costIsEstimate == this.costIsEstimate &&
          other.stepCount == this.stepCount &&
          other.durationMs == this.durationMs &&
          other.queuedAt == this.queuedAt &&
          other.startedAt == this.startedAt &&
          other.finishedAt == this.finishedAt);
}

class RunsCompanion extends UpdateCompanion<RunRow> {
  final Value<String> id;
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<String> agentId;
  final Value<String> triggeredBy;
  final Value<String> state;
  final Value<String?> stateReason;
  final Value<int> version;
  final Value<String> billingModeExpected;
  final Value<String?> billingModeUsed;
  final Value<String?> statusLine;
  final Value<String?> summary;
  final Value<int> costMicros;
  final Value<String> currency;
  final Value<bool> costIsEstimate;
  final Value<int> stepCount;
  final Value<int?> durationMs;
  final Value<DateTime> queuedAt;
  final Value<DateTime?> startedAt;
  final Value<DateTime?> finishedAt;
  final Value<int> rowid;
  const RunsCompanion({
    this.id = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.agentId = const Value.absent(),
    this.triggeredBy = const Value.absent(),
    this.state = const Value.absent(),
    this.stateReason = const Value.absent(),
    this.version = const Value.absent(),
    this.billingModeExpected = const Value.absent(),
    this.billingModeUsed = const Value.absent(),
    this.statusLine = const Value.absent(),
    this.summary = const Value.absent(),
    this.costMicros = const Value.absent(),
    this.currency = const Value.absent(),
    this.costIsEstimate = const Value.absent(),
    this.stepCount = const Value.absent(),
    this.durationMs = const Value.absent(),
    this.queuedAt = const Value.absent(),
    this.startedAt = const Value.absent(),
    this.finishedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  RunsCompanion.insert({
    required String id,
    required String threadId,
    required String channelId,
    required String agentId,
    required String triggeredBy,
    required String state,
    this.stateReason = const Value.absent(),
    required int version,
    required String billingModeExpected,
    this.billingModeUsed = const Value.absent(),
    this.statusLine = const Value.absent(),
    this.summary = const Value.absent(),
    required int costMicros,
    required String currency,
    required bool costIsEstimate,
    required int stepCount,
    this.durationMs = const Value.absent(),
    required DateTime queuedAt,
    this.startedAt = const Value.absent(),
    this.finishedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       threadId = Value(threadId),
       channelId = Value(channelId),
       agentId = Value(agentId),
       triggeredBy = Value(triggeredBy),
       state = Value(state),
       version = Value(version),
       billingModeExpected = Value(billingModeExpected),
       costMicros = Value(costMicros),
       currency = Value(currency),
       costIsEstimate = Value(costIsEstimate),
       stepCount = Value(stepCount),
       queuedAt = Value(queuedAt);
  static Insertable<RunRow> custom({
    Expression<String>? id,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<String>? agentId,
    Expression<String>? triggeredBy,
    Expression<String>? state,
    Expression<String>? stateReason,
    Expression<int>? version,
    Expression<String>? billingModeExpected,
    Expression<String>? billingModeUsed,
    Expression<String>? statusLine,
    Expression<String>? summary,
    Expression<int>? costMicros,
    Expression<String>? currency,
    Expression<bool>? costIsEstimate,
    Expression<int>? stepCount,
    Expression<int>? durationMs,
    Expression<DateTime>? queuedAt,
    Expression<DateTime>? startedAt,
    Expression<DateTime>? finishedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (agentId != null) 'agent_id': agentId,
      if (triggeredBy != null) 'triggered_by': triggeredBy,
      if (state != null) 'state': state,
      if (stateReason != null) 'state_reason': stateReason,
      if (version != null) 'version': version,
      if (billingModeExpected != null)
        'billing_mode_expected': billingModeExpected,
      if (billingModeUsed != null) 'billing_mode_used': billingModeUsed,
      if (statusLine != null) 'status_line': statusLine,
      if (summary != null) 'summary': summary,
      if (costMicros != null) 'cost_micros': costMicros,
      if (currency != null) 'currency': currency,
      if (costIsEstimate != null) 'cost_is_estimate': costIsEstimate,
      if (stepCount != null) 'step_count': stepCount,
      if (durationMs != null) 'duration_ms': durationMs,
      if (queuedAt != null) 'queued_at': queuedAt,
      if (startedAt != null) 'started_at': startedAt,
      if (finishedAt != null) 'finished_at': finishedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  RunsCompanion copyWith({
    Value<String>? id,
    Value<String>? threadId,
    Value<String>? channelId,
    Value<String>? agentId,
    Value<String>? triggeredBy,
    Value<String>? state,
    Value<String?>? stateReason,
    Value<int>? version,
    Value<String>? billingModeExpected,
    Value<String?>? billingModeUsed,
    Value<String?>? statusLine,
    Value<String?>? summary,
    Value<int>? costMicros,
    Value<String>? currency,
    Value<bool>? costIsEstimate,
    Value<int>? stepCount,
    Value<int?>? durationMs,
    Value<DateTime>? queuedAt,
    Value<DateTime?>? startedAt,
    Value<DateTime?>? finishedAt,
    Value<int>? rowid,
  }) {
    return RunsCompanion(
      id: id ?? this.id,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      agentId: agentId ?? this.agentId,
      triggeredBy: triggeredBy ?? this.triggeredBy,
      state: state ?? this.state,
      stateReason: stateReason ?? this.stateReason,
      version: version ?? this.version,
      billingModeExpected: billingModeExpected ?? this.billingModeExpected,
      billingModeUsed: billingModeUsed ?? this.billingModeUsed,
      statusLine: statusLine ?? this.statusLine,
      summary: summary ?? this.summary,
      costMicros: costMicros ?? this.costMicros,
      currency: currency ?? this.currency,
      costIsEstimate: costIsEstimate ?? this.costIsEstimate,
      stepCount: stepCount ?? this.stepCount,
      durationMs: durationMs ?? this.durationMs,
      queuedAt: queuedAt ?? this.queuedAt,
      startedAt: startedAt ?? this.startedAt,
      finishedAt: finishedAt ?? this.finishedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (agentId.present) {
      map['agent_id'] = Variable<String>(agentId.value);
    }
    if (triggeredBy.present) {
      map['triggered_by'] = Variable<String>(triggeredBy.value);
    }
    if (state.present) {
      map['state'] = Variable<String>(state.value);
    }
    if (stateReason.present) {
      map['state_reason'] = Variable<String>(stateReason.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (billingModeExpected.present) {
      map['billing_mode_expected'] = Variable<String>(
        billingModeExpected.value,
      );
    }
    if (billingModeUsed.present) {
      map['billing_mode_used'] = Variable<String>(billingModeUsed.value);
    }
    if (statusLine.present) {
      map['status_line'] = Variable<String>(statusLine.value);
    }
    if (summary.present) {
      map['summary'] = Variable<String>(summary.value);
    }
    if (costMicros.present) {
      map['cost_micros'] = Variable<int>(costMicros.value);
    }
    if (currency.present) {
      map['currency'] = Variable<String>(currency.value);
    }
    if (costIsEstimate.present) {
      map['cost_is_estimate'] = Variable<bool>(costIsEstimate.value);
    }
    if (stepCount.present) {
      map['step_count'] = Variable<int>(stepCount.value);
    }
    if (durationMs.present) {
      map['duration_ms'] = Variable<int>(durationMs.value);
    }
    if (queuedAt.present) {
      map['queued_at'] = Variable<DateTime>(queuedAt.value);
    }
    if (startedAt.present) {
      map['started_at'] = Variable<DateTime>(startedAt.value);
    }
    if (finishedAt.present) {
      map['finished_at'] = Variable<DateTime>(finishedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('RunsCompanion(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('agentId: $agentId, ')
          ..write('triggeredBy: $triggeredBy, ')
          ..write('state: $state, ')
          ..write('stateReason: $stateReason, ')
          ..write('version: $version, ')
          ..write('billingModeExpected: $billingModeExpected, ')
          ..write('billingModeUsed: $billingModeUsed, ')
          ..write('statusLine: $statusLine, ')
          ..write('summary: $summary, ')
          ..write('costMicros: $costMicros, ')
          ..write('currency: $currency, ')
          ..write('costIsEstimate: $costIsEstimate, ')
          ..write('stepCount: $stepCount, ')
          ..write('durationMs: $durationMs, ')
          ..write('queuedAt: $queuedAt, ')
          ..write('startedAt: $startedAt, ')
          ..write('finishedAt: $finishedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $RunWakesTable extends RunWakes
    with TableInfo<$RunWakesTable, RunWakeRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $RunWakesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _agentIdMeta = const VerificationMeta(
    'agentId',
  );
  @override
  late final GeneratedColumn<String> agentId = GeneratedColumn<String>(
    'agent_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sourceRunIdMeta = const VerificationMeta(
    'sourceRunId',
  );
  @override
  late final GeneratedColumn<String> sourceRunId = GeneratedColumn<String>(
    'source_run_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _triggeredByMeta = const VerificationMeta(
    'triggeredBy',
  );
  @override
  late final GeneratedColumn<String> triggeredBy = GeneratedColumn<String>(
    'triggered_by',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _conditionMeta = const VerificationMeta(
    'condition',
  );
  @override
  late final GeneratedColumn<String> condition = GeneratedColumn<String>(
    'condition',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _labelMeta = const VerificationMeta('label');
  @override
  late final GeneratedColumn<String> label = GeneratedColumn<String>(
    'label',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _reasonMeta = const VerificationMeta('reason');
  @override
  late final GeneratedColumn<String> reason = GeneratedColumn<String>(
    'reason',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _outageMeta = const VerificationMeta('outage');
  @override
  late final GeneratedColumn<int> outage = GeneratedColumn<int>(
    'outage',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _notBeforeMeta = const VerificationMeta(
    'notBefore',
  );
  @override
  late final GeneratedColumn<DateTime> notBefore = GeneratedColumn<DateTime>(
    'not_before',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _deadlineMeta = const VerificationMeta(
    'deadline',
  );
  @override
  late final GeneratedColumn<DateTime> deadline = GeneratedColumn<DateTime>(
    'deadline',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateMeta = const VerificationMeta('state');
  @override
  late final GeneratedColumn<String> state = GeneratedColumn<String>(
    'state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateReasonMeta = const VerificationMeta(
    'stateReason',
  );
  @override
  late final GeneratedColumn<String> stateReason = GeneratedColumn<String>(
    'state_reason',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _resultTextMeta = const VerificationMeta(
    'resultText',
  );
  @override
  late final GeneratedColumn<String> resultText = GeneratedColumn<String>(
    'result_text',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _firedRunIdMeta = const VerificationMeta(
    'firedRunId',
  );
  @override
  late final GeneratedColumn<String> firedRunId = GeneratedColumn<String>(
    'fired_run_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _firedIntoRunIdMeta = const VerificationMeta(
    'firedIntoRunId',
  );
  @override
  late final GeneratedColumn<String> firedIntoRunId = GeneratedColumn<String>(
    'fired_into_run_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _endedAtMeta = const VerificationMeta(
    'endedAt',
  );
  @override
  late final GeneratedColumn<DateTime> endedAt = GeneratedColumn<DateTime>(
    'ended_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    agentId,
    threadId,
    sourceRunId,
    triggeredBy,
    kind,
    condition,
    label,
    reason,
    outage,
    notBefore,
    deadline,
    state,
    stateReason,
    resultText,
    firedRunId,
    firedIntoRunId,
    createdAt,
    endedAt,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'run_wakes';
  @override
  VerificationContext validateIntegrity(
    Insertable<RunWakeRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('agent_id')) {
      context.handle(
        _agentIdMeta,
        agentId.isAcceptableOrUnknown(data['agent_id']!, _agentIdMeta),
      );
    } else if (isInserting) {
      context.missing(_agentIdMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('source_run_id')) {
      context.handle(
        _sourceRunIdMeta,
        sourceRunId.isAcceptableOrUnknown(
          data['source_run_id']!,
          _sourceRunIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_sourceRunIdMeta);
    }
    if (data.containsKey('triggered_by')) {
      context.handle(
        _triggeredByMeta,
        triggeredBy.isAcceptableOrUnknown(
          data['triggered_by']!,
          _triggeredByMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_triggeredByMeta);
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('condition')) {
      context.handle(
        _conditionMeta,
        condition.isAcceptableOrUnknown(data['condition']!, _conditionMeta),
      );
    } else if (isInserting) {
      context.missing(_conditionMeta);
    }
    if (data.containsKey('label')) {
      context.handle(
        _labelMeta,
        label.isAcceptableOrUnknown(data['label']!, _labelMeta),
      );
    } else if (isInserting) {
      context.missing(_labelMeta);
    }
    if (data.containsKey('reason')) {
      context.handle(
        _reasonMeta,
        reason.isAcceptableOrUnknown(data['reason']!, _reasonMeta),
      );
    } else if (isInserting) {
      context.missing(_reasonMeta);
    }
    if (data.containsKey('outage')) {
      context.handle(
        _outageMeta,
        outage.isAcceptableOrUnknown(data['outage']!, _outageMeta),
      );
    }
    if (data.containsKey('not_before')) {
      context.handle(
        _notBeforeMeta,
        notBefore.isAcceptableOrUnknown(data['not_before']!, _notBeforeMeta),
      );
    } else if (isInserting) {
      context.missing(_notBeforeMeta);
    }
    if (data.containsKey('deadline')) {
      context.handle(
        _deadlineMeta,
        deadline.isAcceptableOrUnknown(data['deadline']!, _deadlineMeta),
      );
    } else if (isInserting) {
      context.missing(_deadlineMeta);
    }
    if (data.containsKey('state')) {
      context.handle(
        _stateMeta,
        state.isAcceptableOrUnknown(data['state']!, _stateMeta),
      );
    } else if (isInserting) {
      context.missing(_stateMeta);
    }
    if (data.containsKey('state_reason')) {
      context.handle(
        _stateReasonMeta,
        stateReason.isAcceptableOrUnknown(
          data['state_reason']!,
          _stateReasonMeta,
        ),
      );
    }
    if (data.containsKey('result_text')) {
      context.handle(
        _resultTextMeta,
        resultText.isAcceptableOrUnknown(data['result_text']!, _resultTextMeta),
      );
    } else if (isInserting) {
      context.missing(_resultTextMeta);
    }
    if (data.containsKey('fired_run_id')) {
      context.handle(
        _firedRunIdMeta,
        firedRunId.isAcceptableOrUnknown(
          data['fired_run_id']!,
          _firedRunIdMeta,
        ),
      );
    }
    if (data.containsKey('fired_into_run_id')) {
      context.handle(
        _firedIntoRunIdMeta,
        firedIntoRunId.isAcceptableOrUnknown(
          data['fired_into_run_id']!,
          _firedIntoRunIdMeta,
        ),
      );
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('ended_at')) {
      context.handle(
        _endedAtMeta,
        endedAt.isAcceptableOrUnknown(data['ended_at']!, _endedAtMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  RunWakeRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return RunWakeRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      agentId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}agent_id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      sourceRunId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}source_run_id'],
      )!,
      triggeredBy: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}triggered_by'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      condition: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}condition'],
      )!,
      label: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}label'],
      )!,
      reason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reason'],
      )!,
      outage: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}outage'],
      ),
      notBefore: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}not_before'],
      )!,
      deadline: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}deadline'],
      )!,
      state: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state'],
      )!,
      stateReason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state_reason'],
      ),
      resultText: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}result_text'],
      )!,
      firedRunId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}fired_run_id'],
      ),
      firedIntoRunId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}fired_into_run_id'],
      ),
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}created_at'],
      )!,
      endedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}ended_at'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $RunWakesTable createAlias(String alias) {
    return $RunWakesTable(attachedDatabase, alias);
  }
}

class RunWakeRow extends DataClass implements Insertable<RunWakeRow> {
  /// 03 `run_wakes.id`.
  final String id;

  /// 03 `run_wakes.agent_id`.
  final String agentId;

  /// 03 `run_wakes.thread_id`.
  final String threadId;

  /// 03 `run_wakes.source_run_id`.
  final String sourceRunId;

  /// 03 `run_wakes.triggered_by`.
  final String triggeredBy;

  /// 03 `run_wakes.kind`.
  final String kind;

  /// 03 `run_wakes.condition` as JSON text.
  final String condition;

  /// 03 `run_wakes.label`.
  final String label;

  /// 03 `run_wakes.reason`.
  final String reason;

  /// 03 `run_wakes.outage`.
  final int? outage;

  /// 03 `run_wakes.not_before`.
  final DateTime notBefore;

  /// 03 `run_wakes.deadline`.
  final DateTime deadline;

  /// 03 `run_wakes.state`.
  final String state;

  /// 03 `run_wakes.state_reason`.
  final String? stateReason;

  /// 03 `run_wakes.result_text`.
  final String resultText;

  /// 03 `run_wakes.fired_run_id`.
  final String? firedRunId;

  /// 03 `run_wakes.fired_into_run_id`.
  final String? firedIntoRunId;

  /// 03 `run_wakes.created_at`.
  final DateTime createdAt;

  /// 03 `run_wakes.ended_at`.
  final DateTime? endedAt;

  /// 03 `run_wakes.version`.
  final int version;
  const RunWakeRow({
    required this.id,
    required this.agentId,
    required this.threadId,
    required this.sourceRunId,
    required this.triggeredBy,
    required this.kind,
    required this.condition,
    required this.label,
    required this.reason,
    this.outage,
    required this.notBefore,
    required this.deadline,
    required this.state,
    this.stateReason,
    required this.resultText,
    this.firedRunId,
    this.firedIntoRunId,
    required this.createdAt,
    this.endedAt,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['agent_id'] = Variable<String>(agentId);
    map['thread_id'] = Variable<String>(threadId);
    map['source_run_id'] = Variable<String>(sourceRunId);
    map['triggered_by'] = Variable<String>(triggeredBy);
    map['kind'] = Variable<String>(kind);
    map['condition'] = Variable<String>(condition);
    map['label'] = Variable<String>(label);
    map['reason'] = Variable<String>(reason);
    if (!nullToAbsent || outage != null) {
      map['outage'] = Variable<int>(outage);
    }
    map['not_before'] = Variable<DateTime>(notBefore);
    map['deadline'] = Variable<DateTime>(deadline);
    map['state'] = Variable<String>(state);
    if (!nullToAbsent || stateReason != null) {
      map['state_reason'] = Variable<String>(stateReason);
    }
    map['result_text'] = Variable<String>(resultText);
    if (!nullToAbsent || firedRunId != null) {
      map['fired_run_id'] = Variable<String>(firedRunId);
    }
    if (!nullToAbsent || firedIntoRunId != null) {
      map['fired_into_run_id'] = Variable<String>(firedIntoRunId);
    }
    map['created_at'] = Variable<DateTime>(createdAt);
    if (!nullToAbsent || endedAt != null) {
      map['ended_at'] = Variable<DateTime>(endedAt);
    }
    map['version'] = Variable<int>(version);
    return map;
  }

  RunWakesCompanion toCompanion(bool nullToAbsent) {
    return RunWakesCompanion(
      id: Value(id),
      agentId: Value(agentId),
      threadId: Value(threadId),
      sourceRunId: Value(sourceRunId),
      triggeredBy: Value(triggeredBy),
      kind: Value(kind),
      condition: Value(condition),
      label: Value(label),
      reason: Value(reason),
      outage: outage == null && nullToAbsent
          ? const Value.absent()
          : Value(outage),
      notBefore: Value(notBefore),
      deadline: Value(deadline),
      state: Value(state),
      stateReason: stateReason == null && nullToAbsent
          ? const Value.absent()
          : Value(stateReason),
      resultText: Value(resultText),
      firedRunId: firedRunId == null && nullToAbsent
          ? const Value.absent()
          : Value(firedRunId),
      firedIntoRunId: firedIntoRunId == null && nullToAbsent
          ? const Value.absent()
          : Value(firedIntoRunId),
      createdAt: Value(createdAt),
      endedAt: endedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(endedAt),
      version: Value(version),
    );
  }

  factory RunWakeRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return RunWakeRow(
      id: serializer.fromJson<String>(json['id']),
      agentId: serializer.fromJson<String>(json['agentId']),
      threadId: serializer.fromJson<String>(json['threadId']),
      sourceRunId: serializer.fromJson<String>(json['sourceRunId']),
      triggeredBy: serializer.fromJson<String>(json['triggeredBy']),
      kind: serializer.fromJson<String>(json['kind']),
      condition: serializer.fromJson<String>(json['condition']),
      label: serializer.fromJson<String>(json['label']),
      reason: serializer.fromJson<String>(json['reason']),
      outage: serializer.fromJson<int?>(json['outage']),
      notBefore: serializer.fromJson<DateTime>(json['notBefore']),
      deadline: serializer.fromJson<DateTime>(json['deadline']),
      state: serializer.fromJson<String>(json['state']),
      stateReason: serializer.fromJson<String?>(json['stateReason']),
      resultText: serializer.fromJson<String>(json['resultText']),
      firedRunId: serializer.fromJson<String?>(json['firedRunId']),
      firedIntoRunId: serializer.fromJson<String?>(json['firedIntoRunId']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      endedAt: serializer.fromJson<DateTime?>(json['endedAt']),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'agentId': serializer.toJson<String>(agentId),
      'threadId': serializer.toJson<String>(threadId),
      'sourceRunId': serializer.toJson<String>(sourceRunId),
      'triggeredBy': serializer.toJson<String>(triggeredBy),
      'kind': serializer.toJson<String>(kind),
      'condition': serializer.toJson<String>(condition),
      'label': serializer.toJson<String>(label),
      'reason': serializer.toJson<String>(reason),
      'outage': serializer.toJson<int?>(outage),
      'notBefore': serializer.toJson<DateTime>(notBefore),
      'deadline': serializer.toJson<DateTime>(deadline),
      'state': serializer.toJson<String>(state),
      'stateReason': serializer.toJson<String?>(stateReason),
      'resultText': serializer.toJson<String>(resultText),
      'firedRunId': serializer.toJson<String?>(firedRunId),
      'firedIntoRunId': serializer.toJson<String?>(firedIntoRunId),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'endedAt': serializer.toJson<DateTime?>(endedAt),
      'version': serializer.toJson<int>(version),
    };
  }

  RunWakeRow copyWith({
    String? id,
    String? agentId,
    String? threadId,
    String? sourceRunId,
    String? triggeredBy,
    String? kind,
    String? condition,
    String? label,
    String? reason,
    Value<int?> outage = const Value.absent(),
    DateTime? notBefore,
    DateTime? deadline,
    String? state,
    Value<String?> stateReason = const Value.absent(),
    String? resultText,
    Value<String?> firedRunId = const Value.absent(),
    Value<String?> firedIntoRunId = const Value.absent(),
    DateTime? createdAt,
    Value<DateTime?> endedAt = const Value.absent(),
    int? version,
  }) => RunWakeRow(
    id: id ?? this.id,
    agentId: agentId ?? this.agentId,
    threadId: threadId ?? this.threadId,
    sourceRunId: sourceRunId ?? this.sourceRunId,
    triggeredBy: triggeredBy ?? this.triggeredBy,
    kind: kind ?? this.kind,
    condition: condition ?? this.condition,
    label: label ?? this.label,
    reason: reason ?? this.reason,
    outage: outage.present ? outage.value : this.outage,
    notBefore: notBefore ?? this.notBefore,
    deadline: deadline ?? this.deadline,
    state: state ?? this.state,
    stateReason: stateReason.present ? stateReason.value : this.stateReason,
    resultText: resultText ?? this.resultText,
    firedRunId: firedRunId.present ? firedRunId.value : this.firedRunId,
    firedIntoRunId: firedIntoRunId.present
        ? firedIntoRunId.value
        : this.firedIntoRunId,
    createdAt: createdAt ?? this.createdAt,
    endedAt: endedAt.present ? endedAt.value : this.endedAt,
    version: version ?? this.version,
  );
  RunWakeRow copyWithCompanion(RunWakesCompanion data) {
    return RunWakeRow(
      id: data.id.present ? data.id.value : this.id,
      agentId: data.agentId.present ? data.agentId.value : this.agentId,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      sourceRunId: data.sourceRunId.present
          ? data.sourceRunId.value
          : this.sourceRunId,
      triggeredBy: data.triggeredBy.present
          ? data.triggeredBy.value
          : this.triggeredBy,
      kind: data.kind.present ? data.kind.value : this.kind,
      condition: data.condition.present ? data.condition.value : this.condition,
      label: data.label.present ? data.label.value : this.label,
      reason: data.reason.present ? data.reason.value : this.reason,
      outage: data.outage.present ? data.outage.value : this.outage,
      notBefore: data.notBefore.present ? data.notBefore.value : this.notBefore,
      deadline: data.deadline.present ? data.deadline.value : this.deadline,
      state: data.state.present ? data.state.value : this.state,
      stateReason: data.stateReason.present
          ? data.stateReason.value
          : this.stateReason,
      resultText: data.resultText.present
          ? data.resultText.value
          : this.resultText,
      firedRunId: data.firedRunId.present
          ? data.firedRunId.value
          : this.firedRunId,
      firedIntoRunId: data.firedIntoRunId.present
          ? data.firedIntoRunId.value
          : this.firedIntoRunId,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      endedAt: data.endedAt.present ? data.endedAt.value : this.endedAt,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('RunWakeRow(')
          ..write('id: $id, ')
          ..write('agentId: $agentId, ')
          ..write('threadId: $threadId, ')
          ..write('sourceRunId: $sourceRunId, ')
          ..write('triggeredBy: $triggeredBy, ')
          ..write('kind: $kind, ')
          ..write('condition: $condition, ')
          ..write('label: $label, ')
          ..write('reason: $reason, ')
          ..write('outage: $outage, ')
          ..write('notBefore: $notBefore, ')
          ..write('deadline: $deadline, ')
          ..write('state: $state, ')
          ..write('stateReason: $stateReason, ')
          ..write('resultText: $resultText, ')
          ..write('firedRunId: $firedRunId, ')
          ..write('firedIntoRunId: $firedIntoRunId, ')
          ..write('createdAt: $createdAt, ')
          ..write('endedAt: $endedAt, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    agentId,
    threadId,
    sourceRunId,
    triggeredBy,
    kind,
    condition,
    label,
    reason,
    outage,
    notBefore,
    deadline,
    state,
    stateReason,
    resultText,
    firedRunId,
    firedIntoRunId,
    createdAt,
    endedAt,
    version,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is RunWakeRow &&
          other.id == this.id &&
          other.agentId == this.agentId &&
          other.threadId == this.threadId &&
          other.sourceRunId == this.sourceRunId &&
          other.triggeredBy == this.triggeredBy &&
          other.kind == this.kind &&
          other.condition == this.condition &&
          other.label == this.label &&
          other.reason == this.reason &&
          other.outage == this.outage &&
          other.notBefore == this.notBefore &&
          other.deadline == this.deadline &&
          other.state == this.state &&
          other.stateReason == this.stateReason &&
          other.resultText == this.resultText &&
          other.firedRunId == this.firedRunId &&
          other.firedIntoRunId == this.firedIntoRunId &&
          other.createdAt == this.createdAt &&
          other.endedAt == this.endedAt &&
          other.version == this.version);
}

class RunWakesCompanion extends UpdateCompanion<RunWakeRow> {
  final Value<String> id;
  final Value<String> agentId;
  final Value<String> threadId;
  final Value<String> sourceRunId;
  final Value<String> triggeredBy;
  final Value<String> kind;
  final Value<String> condition;
  final Value<String> label;
  final Value<String> reason;
  final Value<int?> outage;
  final Value<DateTime> notBefore;
  final Value<DateTime> deadline;
  final Value<String> state;
  final Value<String?> stateReason;
  final Value<String> resultText;
  final Value<String?> firedRunId;
  final Value<String?> firedIntoRunId;
  final Value<DateTime> createdAt;
  final Value<DateTime?> endedAt;
  final Value<int> version;
  final Value<int> rowid;
  const RunWakesCompanion({
    this.id = const Value.absent(),
    this.agentId = const Value.absent(),
    this.threadId = const Value.absent(),
    this.sourceRunId = const Value.absent(),
    this.triggeredBy = const Value.absent(),
    this.kind = const Value.absent(),
    this.condition = const Value.absent(),
    this.label = const Value.absent(),
    this.reason = const Value.absent(),
    this.outage = const Value.absent(),
    this.notBefore = const Value.absent(),
    this.deadline = const Value.absent(),
    this.state = const Value.absent(),
    this.stateReason = const Value.absent(),
    this.resultText = const Value.absent(),
    this.firedRunId = const Value.absent(),
    this.firedIntoRunId = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.endedAt = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  RunWakesCompanion.insert({
    required String id,
    required String agentId,
    required String threadId,
    required String sourceRunId,
    required String triggeredBy,
    required String kind,
    required String condition,
    required String label,
    required String reason,
    this.outage = const Value.absent(),
    required DateTime notBefore,
    required DateTime deadline,
    required String state,
    this.stateReason = const Value.absent(),
    required String resultText,
    this.firedRunId = const Value.absent(),
    this.firedIntoRunId = const Value.absent(),
    required DateTime createdAt,
    this.endedAt = const Value.absent(),
    required int version,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       agentId = Value(agentId),
       threadId = Value(threadId),
       sourceRunId = Value(sourceRunId),
       triggeredBy = Value(triggeredBy),
       kind = Value(kind),
       condition = Value(condition),
       label = Value(label),
       reason = Value(reason),
       notBefore = Value(notBefore),
       deadline = Value(deadline),
       state = Value(state),
       resultText = Value(resultText),
       createdAt = Value(createdAt),
       version = Value(version);
  static Insertable<RunWakeRow> custom({
    Expression<String>? id,
    Expression<String>? agentId,
    Expression<String>? threadId,
    Expression<String>? sourceRunId,
    Expression<String>? triggeredBy,
    Expression<String>? kind,
    Expression<String>? condition,
    Expression<String>? label,
    Expression<String>? reason,
    Expression<int>? outage,
    Expression<DateTime>? notBefore,
    Expression<DateTime>? deadline,
    Expression<String>? state,
    Expression<String>? stateReason,
    Expression<String>? resultText,
    Expression<String>? firedRunId,
    Expression<String>? firedIntoRunId,
    Expression<DateTime>? createdAt,
    Expression<DateTime>? endedAt,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (agentId != null) 'agent_id': agentId,
      if (threadId != null) 'thread_id': threadId,
      if (sourceRunId != null) 'source_run_id': sourceRunId,
      if (triggeredBy != null) 'triggered_by': triggeredBy,
      if (kind != null) 'kind': kind,
      if (condition != null) 'condition': condition,
      if (label != null) 'label': label,
      if (reason != null) 'reason': reason,
      if (outage != null) 'outage': outage,
      if (notBefore != null) 'not_before': notBefore,
      if (deadline != null) 'deadline': deadline,
      if (state != null) 'state': state,
      if (stateReason != null) 'state_reason': stateReason,
      if (resultText != null) 'result_text': resultText,
      if (firedRunId != null) 'fired_run_id': firedRunId,
      if (firedIntoRunId != null) 'fired_into_run_id': firedIntoRunId,
      if (createdAt != null) 'created_at': createdAt,
      if (endedAt != null) 'ended_at': endedAt,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  RunWakesCompanion copyWith({
    Value<String>? id,
    Value<String>? agentId,
    Value<String>? threadId,
    Value<String>? sourceRunId,
    Value<String>? triggeredBy,
    Value<String>? kind,
    Value<String>? condition,
    Value<String>? label,
    Value<String>? reason,
    Value<int?>? outage,
    Value<DateTime>? notBefore,
    Value<DateTime>? deadline,
    Value<String>? state,
    Value<String?>? stateReason,
    Value<String>? resultText,
    Value<String?>? firedRunId,
    Value<String?>? firedIntoRunId,
    Value<DateTime>? createdAt,
    Value<DateTime?>? endedAt,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return RunWakesCompanion(
      id: id ?? this.id,
      agentId: agentId ?? this.agentId,
      threadId: threadId ?? this.threadId,
      sourceRunId: sourceRunId ?? this.sourceRunId,
      triggeredBy: triggeredBy ?? this.triggeredBy,
      kind: kind ?? this.kind,
      condition: condition ?? this.condition,
      label: label ?? this.label,
      reason: reason ?? this.reason,
      outage: outage ?? this.outage,
      notBefore: notBefore ?? this.notBefore,
      deadline: deadline ?? this.deadline,
      state: state ?? this.state,
      stateReason: stateReason ?? this.stateReason,
      resultText: resultText ?? this.resultText,
      firedRunId: firedRunId ?? this.firedRunId,
      firedIntoRunId: firedIntoRunId ?? this.firedIntoRunId,
      createdAt: createdAt ?? this.createdAt,
      endedAt: endedAt ?? this.endedAt,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (agentId.present) {
      map['agent_id'] = Variable<String>(agentId.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (sourceRunId.present) {
      map['source_run_id'] = Variable<String>(sourceRunId.value);
    }
    if (triggeredBy.present) {
      map['triggered_by'] = Variable<String>(triggeredBy.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (condition.present) {
      map['condition'] = Variable<String>(condition.value);
    }
    if (label.present) {
      map['label'] = Variable<String>(label.value);
    }
    if (reason.present) {
      map['reason'] = Variable<String>(reason.value);
    }
    if (outage.present) {
      map['outage'] = Variable<int>(outage.value);
    }
    if (notBefore.present) {
      map['not_before'] = Variable<DateTime>(notBefore.value);
    }
    if (deadline.present) {
      map['deadline'] = Variable<DateTime>(deadline.value);
    }
    if (state.present) {
      map['state'] = Variable<String>(state.value);
    }
    if (stateReason.present) {
      map['state_reason'] = Variable<String>(stateReason.value);
    }
    if (resultText.present) {
      map['result_text'] = Variable<String>(resultText.value);
    }
    if (firedRunId.present) {
      map['fired_run_id'] = Variable<String>(firedRunId.value);
    }
    if (firedIntoRunId.present) {
      map['fired_into_run_id'] = Variable<String>(firedIntoRunId.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (endedAt.present) {
      map['ended_at'] = Variable<DateTime>(endedAt.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('RunWakesCompanion(')
          ..write('id: $id, ')
          ..write('agentId: $agentId, ')
          ..write('threadId: $threadId, ')
          ..write('sourceRunId: $sourceRunId, ')
          ..write('triggeredBy: $triggeredBy, ')
          ..write('kind: $kind, ')
          ..write('condition: $condition, ')
          ..write('label: $label, ')
          ..write('reason: $reason, ')
          ..write('outage: $outage, ')
          ..write('notBefore: $notBefore, ')
          ..write('deadline: $deadline, ')
          ..write('state: $state, ')
          ..write('stateReason: $stateReason, ')
          ..write('resultText: $resultText, ')
          ..write('firedRunId: $firedRunId, ')
          ..write('firedIntoRunId: $firedIntoRunId, ')
          ..write('createdAt: $createdAt, ')
          ..write('endedAt: $endedAt, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $AgentsTable extends Agents with TableInfo<$AgentsTable, AgentRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $AgentsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _principalIdMeta = const VerificationMeta(
    'principalId',
  );
  @override
  late final GeneratedColumn<String> principalId = GeneratedColumn<String>(
    'principal_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _handleMeta = const VerificationMeta('handle');
  @override
  late final GeneratedColumn<String> handle = GeneratedColumn<String>(
    'handle',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _displayNameMeta = const VerificationMeta(
    'displayName',
  );
  @override
  late final GeneratedColumn<String> displayName = GeneratedColumn<String>(
    'display_name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _avatarFileIdMeta = const VerificationMeta(
    'avatarFileId',
  );
  @override
  late final GeneratedColumn<String> avatarFileId = GeneratedColumn<String>(
    'avatar_file_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _descriptionMeta = const VerificationMeta(
    'description',
  );
  @override
  late final GeneratedColumn<String> description = GeneratedColumn<String>(
    'description',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _billingModeMeta = const VerificationMeta(
    'billingMode',
  );
  @override
  late final GeneratedColumn<String> billingMode = GeneratedColumn<String>(
    'billing_mode',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _toolClassMeta = const VerificationMeta(
    'toolClass',
  );
  @override
  late final GeneratedColumn<String> toolClass = GeneratedColumn<String>(
    'tool_class',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _reportedRuntimeStateMeta =
      const VerificationMeta('reportedRuntimeState');
  @override
  late final GeneratedColumn<String> reportedRuntimeState =
      GeneratedColumn<String>(
        'reported_runtime_state',
        aliasedName,
        false,
        type: DriftSqlType.string,
        requiredDuringInsert: true,
      );
  static const VerificationMeta _reportedBillingModeMeta =
      const VerificationMeta('reportedBillingMode');
  @override
  late final GeneratedColumn<String> reportedBillingMode =
      GeneratedColumn<String>(
        'reported_billing_mode',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    principalId,
    handle,
    displayName,
    avatarFileId,
    description,
    billingMode,
    toolClass,
    reportedRuntimeState,
    reportedBillingMode,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'agents';
  @override
  VerificationContext validateIntegrity(
    Insertable<AgentRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('principal_id')) {
      context.handle(
        _principalIdMeta,
        principalId.isAcceptableOrUnknown(
          data['principal_id']!,
          _principalIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_principalIdMeta);
    }
    if (data.containsKey('handle')) {
      context.handle(
        _handleMeta,
        handle.isAcceptableOrUnknown(data['handle']!, _handleMeta),
      );
    } else if (isInserting) {
      context.missing(_handleMeta);
    }
    if (data.containsKey('display_name')) {
      context.handle(
        _displayNameMeta,
        displayName.isAcceptableOrUnknown(
          data['display_name']!,
          _displayNameMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_displayNameMeta);
    }
    if (data.containsKey('avatar_file_id')) {
      context.handle(
        _avatarFileIdMeta,
        avatarFileId.isAcceptableOrUnknown(
          data['avatar_file_id']!,
          _avatarFileIdMeta,
        ),
      );
    }
    if (data.containsKey('description')) {
      context.handle(
        _descriptionMeta,
        description.isAcceptableOrUnknown(
          data['description']!,
          _descriptionMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_descriptionMeta);
    }
    if (data.containsKey('billing_mode')) {
      context.handle(
        _billingModeMeta,
        billingMode.isAcceptableOrUnknown(
          data['billing_mode']!,
          _billingModeMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_billingModeMeta);
    }
    if (data.containsKey('tool_class')) {
      context.handle(
        _toolClassMeta,
        toolClass.isAcceptableOrUnknown(data['tool_class']!, _toolClassMeta),
      );
    } else if (isInserting) {
      context.missing(_toolClassMeta);
    }
    if (data.containsKey('reported_runtime_state')) {
      context.handle(
        _reportedRuntimeStateMeta,
        reportedRuntimeState.isAcceptableOrUnknown(
          data['reported_runtime_state']!,
          _reportedRuntimeStateMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_reportedRuntimeStateMeta);
    }
    if (data.containsKey('reported_billing_mode')) {
      context.handle(
        _reportedBillingModeMeta,
        reportedBillingMode.isAcceptableOrUnknown(
          data['reported_billing_mode']!,
          _reportedBillingModeMeta,
        ),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {principalId};
  @override
  AgentRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return AgentRow(
      principalId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}principal_id'],
      )!,
      handle: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}handle'],
      )!,
      displayName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}display_name'],
      )!,
      avatarFileId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}avatar_file_id'],
      ),
      description: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}description'],
      )!,
      billingMode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}billing_mode'],
      )!,
      toolClass: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}tool_class'],
      )!,
      reportedRuntimeState: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reported_runtime_state'],
      )!,
      reportedBillingMode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reported_billing_mode'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $AgentsTable createAlias(String alias) {
    return $AgentsTable(attachedDatabase, alias);
  }
}

class AgentRow extends DataClass implements Insertable<AgentRow> {
  /// 03 `agents.principal_id`.
  final String principalId;

  /// 03 `principals.handle`.
  final String handle;

  /// 03 `principals.display_name`.
  final String displayName;

  /// 03 `principals.avatar_file_id`.
  final String? avatarFileId;

  /// 03 `agents.description`.
  final String description;

  /// 03 `agents.billing_mode`.
  final String billingMode;

  /// 03 `agents.tool_class`.
  final String toolClass;

  /// 03 `agents.reported_runtime_state`.
  final String reportedRuntimeState;

  /// 03 `agents.reported_billing_mode`.
  final String? reportedBillingMode;

  /// 03 `agents.version`.
  final int version;
  const AgentRow({
    required this.principalId,
    required this.handle,
    required this.displayName,
    this.avatarFileId,
    required this.description,
    required this.billingMode,
    required this.toolClass,
    required this.reportedRuntimeState,
    this.reportedBillingMode,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['principal_id'] = Variable<String>(principalId);
    map['handle'] = Variable<String>(handle);
    map['display_name'] = Variable<String>(displayName);
    if (!nullToAbsent || avatarFileId != null) {
      map['avatar_file_id'] = Variable<String>(avatarFileId);
    }
    map['description'] = Variable<String>(description);
    map['billing_mode'] = Variable<String>(billingMode);
    map['tool_class'] = Variable<String>(toolClass);
    map['reported_runtime_state'] = Variable<String>(reportedRuntimeState);
    if (!nullToAbsent || reportedBillingMode != null) {
      map['reported_billing_mode'] = Variable<String>(reportedBillingMode);
    }
    map['version'] = Variable<int>(version);
    return map;
  }

  AgentsCompanion toCompanion(bool nullToAbsent) {
    return AgentsCompanion(
      principalId: Value(principalId),
      handle: Value(handle),
      displayName: Value(displayName),
      avatarFileId: avatarFileId == null && nullToAbsent
          ? const Value.absent()
          : Value(avatarFileId),
      description: Value(description),
      billingMode: Value(billingMode),
      toolClass: Value(toolClass),
      reportedRuntimeState: Value(reportedRuntimeState),
      reportedBillingMode: reportedBillingMode == null && nullToAbsent
          ? const Value.absent()
          : Value(reportedBillingMode),
      version: Value(version),
    );
  }

  factory AgentRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return AgentRow(
      principalId: serializer.fromJson<String>(json['principalId']),
      handle: serializer.fromJson<String>(json['handle']),
      displayName: serializer.fromJson<String>(json['displayName']),
      avatarFileId: serializer.fromJson<String?>(json['avatarFileId']),
      description: serializer.fromJson<String>(json['description']),
      billingMode: serializer.fromJson<String>(json['billingMode']),
      toolClass: serializer.fromJson<String>(json['toolClass']),
      reportedRuntimeState: serializer.fromJson<String>(
        json['reportedRuntimeState'],
      ),
      reportedBillingMode: serializer.fromJson<String?>(
        json['reportedBillingMode'],
      ),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'principalId': serializer.toJson<String>(principalId),
      'handle': serializer.toJson<String>(handle),
      'displayName': serializer.toJson<String>(displayName),
      'avatarFileId': serializer.toJson<String?>(avatarFileId),
      'description': serializer.toJson<String>(description),
      'billingMode': serializer.toJson<String>(billingMode),
      'toolClass': serializer.toJson<String>(toolClass),
      'reportedRuntimeState': serializer.toJson<String>(reportedRuntimeState),
      'reportedBillingMode': serializer.toJson<String?>(reportedBillingMode),
      'version': serializer.toJson<int>(version),
    };
  }

  AgentRow copyWith({
    String? principalId,
    String? handle,
    String? displayName,
    Value<String?> avatarFileId = const Value.absent(),
    String? description,
    String? billingMode,
    String? toolClass,
    String? reportedRuntimeState,
    Value<String?> reportedBillingMode = const Value.absent(),
    int? version,
  }) => AgentRow(
    principalId: principalId ?? this.principalId,
    handle: handle ?? this.handle,
    displayName: displayName ?? this.displayName,
    avatarFileId: avatarFileId.present ? avatarFileId.value : this.avatarFileId,
    description: description ?? this.description,
    billingMode: billingMode ?? this.billingMode,
    toolClass: toolClass ?? this.toolClass,
    reportedRuntimeState: reportedRuntimeState ?? this.reportedRuntimeState,
    reportedBillingMode: reportedBillingMode.present
        ? reportedBillingMode.value
        : this.reportedBillingMode,
    version: version ?? this.version,
  );
  AgentRow copyWithCompanion(AgentsCompanion data) {
    return AgentRow(
      principalId: data.principalId.present
          ? data.principalId.value
          : this.principalId,
      handle: data.handle.present ? data.handle.value : this.handle,
      displayName: data.displayName.present
          ? data.displayName.value
          : this.displayName,
      avatarFileId: data.avatarFileId.present
          ? data.avatarFileId.value
          : this.avatarFileId,
      description: data.description.present
          ? data.description.value
          : this.description,
      billingMode: data.billingMode.present
          ? data.billingMode.value
          : this.billingMode,
      toolClass: data.toolClass.present ? data.toolClass.value : this.toolClass,
      reportedRuntimeState: data.reportedRuntimeState.present
          ? data.reportedRuntimeState.value
          : this.reportedRuntimeState,
      reportedBillingMode: data.reportedBillingMode.present
          ? data.reportedBillingMode.value
          : this.reportedBillingMode,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('AgentRow(')
          ..write('principalId: $principalId, ')
          ..write('handle: $handle, ')
          ..write('displayName: $displayName, ')
          ..write('avatarFileId: $avatarFileId, ')
          ..write('description: $description, ')
          ..write('billingMode: $billingMode, ')
          ..write('toolClass: $toolClass, ')
          ..write('reportedRuntimeState: $reportedRuntimeState, ')
          ..write('reportedBillingMode: $reportedBillingMode, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    principalId,
    handle,
    displayName,
    avatarFileId,
    description,
    billingMode,
    toolClass,
    reportedRuntimeState,
    reportedBillingMode,
    version,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is AgentRow &&
          other.principalId == this.principalId &&
          other.handle == this.handle &&
          other.displayName == this.displayName &&
          other.avatarFileId == this.avatarFileId &&
          other.description == this.description &&
          other.billingMode == this.billingMode &&
          other.toolClass == this.toolClass &&
          other.reportedRuntimeState == this.reportedRuntimeState &&
          other.reportedBillingMode == this.reportedBillingMode &&
          other.version == this.version);
}

class AgentsCompanion extends UpdateCompanion<AgentRow> {
  final Value<String> principalId;
  final Value<String> handle;
  final Value<String> displayName;
  final Value<String?> avatarFileId;
  final Value<String> description;
  final Value<String> billingMode;
  final Value<String> toolClass;
  final Value<String> reportedRuntimeState;
  final Value<String?> reportedBillingMode;
  final Value<int> version;
  final Value<int> rowid;
  const AgentsCompanion({
    this.principalId = const Value.absent(),
    this.handle = const Value.absent(),
    this.displayName = const Value.absent(),
    this.avatarFileId = const Value.absent(),
    this.description = const Value.absent(),
    this.billingMode = const Value.absent(),
    this.toolClass = const Value.absent(),
    this.reportedRuntimeState = const Value.absent(),
    this.reportedBillingMode = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  AgentsCompanion.insert({
    required String principalId,
    required String handle,
    required String displayName,
    this.avatarFileId = const Value.absent(),
    required String description,
    required String billingMode,
    required String toolClass,
    required String reportedRuntimeState,
    this.reportedBillingMode = const Value.absent(),
    required int version,
    this.rowid = const Value.absent(),
  }) : principalId = Value(principalId),
       handle = Value(handle),
       displayName = Value(displayName),
       description = Value(description),
       billingMode = Value(billingMode),
       toolClass = Value(toolClass),
       reportedRuntimeState = Value(reportedRuntimeState),
       version = Value(version);
  static Insertable<AgentRow> custom({
    Expression<String>? principalId,
    Expression<String>? handle,
    Expression<String>? displayName,
    Expression<String>? avatarFileId,
    Expression<String>? description,
    Expression<String>? billingMode,
    Expression<String>? toolClass,
    Expression<String>? reportedRuntimeState,
    Expression<String>? reportedBillingMode,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (principalId != null) 'principal_id': principalId,
      if (handle != null) 'handle': handle,
      if (displayName != null) 'display_name': displayName,
      if (avatarFileId != null) 'avatar_file_id': avatarFileId,
      if (description != null) 'description': description,
      if (billingMode != null) 'billing_mode': billingMode,
      if (toolClass != null) 'tool_class': toolClass,
      if (reportedRuntimeState != null)
        'reported_runtime_state': reportedRuntimeState,
      if (reportedBillingMode != null)
        'reported_billing_mode': reportedBillingMode,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  AgentsCompanion copyWith({
    Value<String>? principalId,
    Value<String>? handle,
    Value<String>? displayName,
    Value<String?>? avatarFileId,
    Value<String>? description,
    Value<String>? billingMode,
    Value<String>? toolClass,
    Value<String>? reportedRuntimeState,
    Value<String?>? reportedBillingMode,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return AgentsCompanion(
      principalId: principalId ?? this.principalId,
      handle: handle ?? this.handle,
      displayName: displayName ?? this.displayName,
      avatarFileId: avatarFileId ?? this.avatarFileId,
      description: description ?? this.description,
      billingMode: billingMode ?? this.billingMode,
      toolClass: toolClass ?? this.toolClass,
      reportedRuntimeState: reportedRuntimeState ?? this.reportedRuntimeState,
      reportedBillingMode: reportedBillingMode ?? this.reportedBillingMode,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (principalId.present) {
      map['principal_id'] = Variable<String>(principalId.value);
    }
    if (handle.present) {
      map['handle'] = Variable<String>(handle.value);
    }
    if (displayName.present) {
      map['display_name'] = Variable<String>(displayName.value);
    }
    if (avatarFileId.present) {
      map['avatar_file_id'] = Variable<String>(avatarFileId.value);
    }
    if (description.present) {
      map['description'] = Variable<String>(description.value);
    }
    if (billingMode.present) {
      map['billing_mode'] = Variable<String>(billingMode.value);
    }
    if (toolClass.present) {
      map['tool_class'] = Variable<String>(toolClass.value);
    }
    if (reportedRuntimeState.present) {
      map['reported_runtime_state'] = Variable<String>(
        reportedRuntimeState.value,
      );
    }
    if (reportedBillingMode.present) {
      map['reported_billing_mode'] = Variable<String>(
        reportedBillingMode.value,
      );
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('AgentsCompanion(')
          ..write('principalId: $principalId, ')
          ..write('handle: $handle, ')
          ..write('displayName: $displayName, ')
          ..write('avatarFileId: $avatarFileId, ')
          ..write('description: $description, ')
          ..write('billingMode: $billingMode, ')
          ..write('toolClass: $toolClass, ')
          ..write('reportedRuntimeState: $reportedRuntimeState, ')
          ..write('reportedBillingMode: $reportedBillingMode, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $PrincipalsTable extends Principals
    with TableInfo<$PrincipalsTable, PrincipalRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $PrincipalsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _handleMeta = const VerificationMeta('handle');
  @override
  late final GeneratedColumn<String> handle = GeneratedColumn<String>(
    'handle',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _displayNameMeta = const VerificationMeta(
    'displayName',
  );
  @override
  late final GeneratedColumn<String> displayName = GeneratedColumn<String>(
    'display_name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _avatarFileIdMeta = const VerificationMeta(
    'avatarFileId',
  );
  @override
  late final GeneratedColumn<String> avatarFileId = GeneratedColumn<String>(
    'avatar_file_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    kind,
    handle,
    displayName,
    avatarFileId,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'principals';
  @override
  VerificationContext validateIntegrity(
    Insertable<PrincipalRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('handle')) {
      context.handle(
        _handleMeta,
        handle.isAcceptableOrUnknown(data['handle']!, _handleMeta),
      );
    } else if (isInserting) {
      context.missing(_handleMeta);
    }
    if (data.containsKey('display_name')) {
      context.handle(
        _displayNameMeta,
        displayName.isAcceptableOrUnknown(
          data['display_name']!,
          _displayNameMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_displayNameMeta);
    }
    if (data.containsKey('avatar_file_id')) {
      context.handle(
        _avatarFileIdMeta,
        avatarFileId.isAcceptableOrUnknown(
          data['avatar_file_id']!,
          _avatarFileIdMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  PrincipalRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return PrincipalRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      handle: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}handle'],
      )!,
      displayName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}display_name'],
      )!,
      avatarFileId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}avatar_file_id'],
      ),
    );
  }

  @override
  $PrincipalsTable createAlias(String alias) {
    return $PrincipalsTable(attachedDatabase, alias);
  }
}

class PrincipalRow extends DataClass implements Insertable<PrincipalRow> {
  /// 03 `principals.id`.
  final String id;

  /// 03 `principals.kind`.
  final String kind;

  /// 03 `principals.handle`.
  final String handle;

  /// 03 `principals.display_name`.
  final String displayName;

  /// 03 `principals.avatar_file_id`.
  final String? avatarFileId;
  const PrincipalRow({
    required this.id,
    required this.kind,
    required this.handle,
    required this.displayName,
    this.avatarFileId,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['kind'] = Variable<String>(kind);
    map['handle'] = Variable<String>(handle);
    map['display_name'] = Variable<String>(displayName);
    if (!nullToAbsent || avatarFileId != null) {
      map['avatar_file_id'] = Variable<String>(avatarFileId);
    }
    return map;
  }

  PrincipalsCompanion toCompanion(bool nullToAbsent) {
    return PrincipalsCompanion(
      id: Value(id),
      kind: Value(kind),
      handle: Value(handle),
      displayName: Value(displayName),
      avatarFileId: avatarFileId == null && nullToAbsent
          ? const Value.absent()
          : Value(avatarFileId),
    );
  }

  factory PrincipalRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return PrincipalRow(
      id: serializer.fromJson<String>(json['id']),
      kind: serializer.fromJson<String>(json['kind']),
      handle: serializer.fromJson<String>(json['handle']),
      displayName: serializer.fromJson<String>(json['displayName']),
      avatarFileId: serializer.fromJson<String?>(json['avatarFileId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'kind': serializer.toJson<String>(kind),
      'handle': serializer.toJson<String>(handle),
      'displayName': serializer.toJson<String>(displayName),
      'avatarFileId': serializer.toJson<String?>(avatarFileId),
    };
  }

  PrincipalRow copyWith({
    String? id,
    String? kind,
    String? handle,
    String? displayName,
    Value<String?> avatarFileId = const Value.absent(),
  }) => PrincipalRow(
    id: id ?? this.id,
    kind: kind ?? this.kind,
    handle: handle ?? this.handle,
    displayName: displayName ?? this.displayName,
    avatarFileId: avatarFileId.present ? avatarFileId.value : this.avatarFileId,
  );
  PrincipalRow copyWithCompanion(PrincipalsCompanion data) {
    return PrincipalRow(
      id: data.id.present ? data.id.value : this.id,
      kind: data.kind.present ? data.kind.value : this.kind,
      handle: data.handle.present ? data.handle.value : this.handle,
      displayName: data.displayName.present
          ? data.displayName.value
          : this.displayName,
      avatarFileId: data.avatarFileId.present
          ? data.avatarFileId.value
          : this.avatarFileId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('PrincipalRow(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('handle: $handle, ')
          ..write('displayName: $displayName, ')
          ..write('avatarFileId: $avatarFileId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(id, kind, handle, displayName, avatarFileId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is PrincipalRow &&
          other.id == this.id &&
          other.kind == this.kind &&
          other.handle == this.handle &&
          other.displayName == this.displayName &&
          other.avatarFileId == this.avatarFileId);
}

class PrincipalsCompanion extends UpdateCompanion<PrincipalRow> {
  final Value<String> id;
  final Value<String> kind;
  final Value<String> handle;
  final Value<String> displayName;
  final Value<String?> avatarFileId;
  final Value<int> rowid;
  const PrincipalsCompanion({
    this.id = const Value.absent(),
    this.kind = const Value.absent(),
    this.handle = const Value.absent(),
    this.displayName = const Value.absent(),
    this.avatarFileId = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  PrincipalsCompanion.insert({
    required String id,
    required String kind,
    required String handle,
    required String displayName,
    this.avatarFileId = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       kind = Value(kind),
       handle = Value(handle),
       displayName = Value(displayName);
  static Insertable<PrincipalRow> custom({
    Expression<String>? id,
    Expression<String>? kind,
    Expression<String>? handle,
    Expression<String>? displayName,
    Expression<String>? avatarFileId,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (kind != null) 'kind': kind,
      if (handle != null) 'handle': handle,
      if (displayName != null) 'display_name': displayName,
      if (avatarFileId != null) 'avatar_file_id': avatarFileId,
      if (rowid != null) 'rowid': rowid,
    });
  }

  PrincipalsCompanion copyWith({
    Value<String>? id,
    Value<String>? kind,
    Value<String>? handle,
    Value<String>? displayName,
    Value<String?>? avatarFileId,
    Value<int>? rowid,
  }) {
    return PrincipalsCompanion(
      id: id ?? this.id,
      kind: kind ?? this.kind,
      handle: handle ?? this.handle,
      displayName: displayName ?? this.displayName,
      avatarFileId: avatarFileId ?? this.avatarFileId,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (handle.present) {
      map['handle'] = Variable<String>(handle.value);
    }
    if (displayName.present) {
      map['display_name'] = Variable<String>(displayName.value);
    }
    if (avatarFileId.present) {
      map['avatar_file_id'] = Variable<String>(avatarFileId.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('PrincipalsCompanion(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('handle: $handle, ')
          ..write('displayName: $displayName, ')
          ..write('avatarFileId: $avatarFileId, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $CommandsTable extends Commands
    with TableInfo<$CommandsTable, CommandRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $CommandsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _ownerPrincipalIdMeta = const VerificationMeta(
    'ownerPrincipalId',
  );
  @override
  late final GeneratedColumn<String> ownerPrincipalId = GeneratedColumn<String>(
    'owner_principal_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _descriptionMeta = const VerificationMeta(
    'description',
  );
  @override
  late final GeneratedColumn<String> description = GeneratedColumn<String>(
    'description',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _scopeKindMeta = const VerificationMeta(
    'scopeKind',
  );
  @override
  late final GeneratedColumn<String> scopeKind = GeneratedColumn<String>(
    'scope_kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _scopeIdMeta = const VerificationMeta(
    'scopeId',
  );
  @override
  late final GeneratedColumn<String> scopeId = GeneratedColumn<String>(
    'scope_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _optionsMeta = const VerificationMeta(
    'options',
  );
  @override
  late final GeneratedColumn<String> options = GeneratedColumn<String>(
    'options',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _requiredLevelMeta = const VerificationMeta(
    'requiredLevel',
  );
  @override
  late final GeneratedColumn<String> requiredLevel = GeneratedColumn<String>(
    'required_level',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _controlMeta = const VerificationMeta(
    'control',
  );
  @override
  late final GeneratedColumn<bool> control = GeneratedColumn<bool>(
    'control',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("control" IN (0, 1))',
    ),
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    ownerPrincipalId,
    name,
    description,
    scopeKind,
    scopeId,
    options,
    requiredLevel,
    control,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'commands';
  @override
  VerificationContext validateIntegrity(
    Insertable<CommandRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('owner_principal_id')) {
      context.handle(
        _ownerPrincipalIdMeta,
        ownerPrincipalId.isAcceptableOrUnknown(
          data['owner_principal_id']!,
          _ownerPrincipalIdMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_ownerPrincipalIdMeta);
    }
    if (data.containsKey('name')) {
      context.handle(
        _nameMeta,
        name.isAcceptableOrUnknown(data['name']!, _nameMeta),
      );
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('description')) {
      context.handle(
        _descriptionMeta,
        description.isAcceptableOrUnknown(
          data['description']!,
          _descriptionMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_descriptionMeta);
    }
    if (data.containsKey('scope_kind')) {
      context.handle(
        _scopeKindMeta,
        scopeKind.isAcceptableOrUnknown(data['scope_kind']!, _scopeKindMeta),
      );
    } else if (isInserting) {
      context.missing(_scopeKindMeta);
    }
    if (data.containsKey('scope_id')) {
      context.handle(
        _scopeIdMeta,
        scopeId.isAcceptableOrUnknown(data['scope_id']!, _scopeIdMeta),
      );
    }
    if (data.containsKey('options')) {
      context.handle(
        _optionsMeta,
        options.isAcceptableOrUnknown(data['options']!, _optionsMeta),
      );
    } else if (isInserting) {
      context.missing(_optionsMeta);
    }
    if (data.containsKey('required_level')) {
      context.handle(
        _requiredLevelMeta,
        requiredLevel.isAcceptableOrUnknown(
          data['required_level']!,
          _requiredLevelMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_requiredLevelMeta);
    }
    if (data.containsKey('control')) {
      context.handle(
        _controlMeta,
        control.isAcceptableOrUnknown(data['control']!, _controlMeta),
      );
    } else if (isInserting) {
      context.missing(_controlMeta);
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  CommandRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return CommandRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      ownerPrincipalId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}owner_principal_id'],
      )!,
      name: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}name'],
      )!,
      description: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}description'],
      )!,
      scopeKind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}scope_kind'],
      )!,
      scopeId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}scope_id'],
      ),
      options: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}options'],
      )!,
      requiredLevel: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}required_level'],
      )!,
      control: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}control'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $CommandsTable createAlias(String alias) {
    return $CommandsTable(attachedDatabase, alias);
  }
}

class CommandRow extends DataClass implements Insertable<CommandRow> {
  /// 03 `commands.id`.
  final String id;

  /// 03 `commands.owner_principal_id`.
  final String ownerPrincipalId;

  /// 03 `commands.name`.
  final String name;

  /// 03 `commands.description`.
  final String description;

  /// 03 `commands.scope_kind`.
  final String scopeKind;

  /// API `Command.scope_id` (03 `scope_space_id` or `scope_channel_id`).
  final String? scopeId;

  /// 03 `commands.options` as JSON text.
  final String options;

  /// 03 `commands.required_level`.
  final String requiredLevel;

  /// 03 `commands.control`.
  final bool control;

  /// 03 `commands.version`.
  final int version;
  const CommandRow({
    required this.id,
    required this.ownerPrincipalId,
    required this.name,
    required this.description,
    required this.scopeKind,
    this.scopeId,
    required this.options,
    required this.requiredLevel,
    required this.control,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['owner_principal_id'] = Variable<String>(ownerPrincipalId);
    map['name'] = Variable<String>(name);
    map['description'] = Variable<String>(description);
    map['scope_kind'] = Variable<String>(scopeKind);
    if (!nullToAbsent || scopeId != null) {
      map['scope_id'] = Variable<String>(scopeId);
    }
    map['options'] = Variable<String>(options);
    map['required_level'] = Variable<String>(requiredLevel);
    map['control'] = Variable<bool>(control);
    map['version'] = Variable<int>(version);
    return map;
  }

  CommandsCompanion toCompanion(bool nullToAbsent) {
    return CommandsCompanion(
      id: Value(id),
      ownerPrincipalId: Value(ownerPrincipalId),
      name: Value(name),
      description: Value(description),
      scopeKind: Value(scopeKind),
      scopeId: scopeId == null && nullToAbsent
          ? const Value.absent()
          : Value(scopeId),
      options: Value(options),
      requiredLevel: Value(requiredLevel),
      control: Value(control),
      version: Value(version),
    );
  }

  factory CommandRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return CommandRow(
      id: serializer.fromJson<String>(json['id']),
      ownerPrincipalId: serializer.fromJson<String>(json['ownerPrincipalId']),
      name: serializer.fromJson<String>(json['name']),
      description: serializer.fromJson<String>(json['description']),
      scopeKind: serializer.fromJson<String>(json['scopeKind']),
      scopeId: serializer.fromJson<String?>(json['scopeId']),
      options: serializer.fromJson<String>(json['options']),
      requiredLevel: serializer.fromJson<String>(json['requiredLevel']),
      control: serializer.fromJson<bool>(json['control']),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'ownerPrincipalId': serializer.toJson<String>(ownerPrincipalId),
      'name': serializer.toJson<String>(name),
      'description': serializer.toJson<String>(description),
      'scopeKind': serializer.toJson<String>(scopeKind),
      'scopeId': serializer.toJson<String?>(scopeId),
      'options': serializer.toJson<String>(options),
      'requiredLevel': serializer.toJson<String>(requiredLevel),
      'control': serializer.toJson<bool>(control),
      'version': serializer.toJson<int>(version),
    };
  }

  CommandRow copyWith({
    String? id,
    String? ownerPrincipalId,
    String? name,
    String? description,
    String? scopeKind,
    Value<String?> scopeId = const Value.absent(),
    String? options,
    String? requiredLevel,
    bool? control,
    int? version,
  }) => CommandRow(
    id: id ?? this.id,
    ownerPrincipalId: ownerPrincipalId ?? this.ownerPrincipalId,
    name: name ?? this.name,
    description: description ?? this.description,
    scopeKind: scopeKind ?? this.scopeKind,
    scopeId: scopeId.present ? scopeId.value : this.scopeId,
    options: options ?? this.options,
    requiredLevel: requiredLevel ?? this.requiredLevel,
    control: control ?? this.control,
    version: version ?? this.version,
  );
  CommandRow copyWithCompanion(CommandsCompanion data) {
    return CommandRow(
      id: data.id.present ? data.id.value : this.id,
      ownerPrincipalId: data.ownerPrincipalId.present
          ? data.ownerPrincipalId.value
          : this.ownerPrincipalId,
      name: data.name.present ? data.name.value : this.name,
      description: data.description.present
          ? data.description.value
          : this.description,
      scopeKind: data.scopeKind.present ? data.scopeKind.value : this.scopeKind,
      scopeId: data.scopeId.present ? data.scopeId.value : this.scopeId,
      options: data.options.present ? data.options.value : this.options,
      requiredLevel: data.requiredLevel.present
          ? data.requiredLevel.value
          : this.requiredLevel,
      control: data.control.present ? data.control.value : this.control,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('CommandRow(')
          ..write('id: $id, ')
          ..write('ownerPrincipalId: $ownerPrincipalId, ')
          ..write('name: $name, ')
          ..write('description: $description, ')
          ..write('scopeKind: $scopeKind, ')
          ..write('scopeId: $scopeId, ')
          ..write('options: $options, ')
          ..write('requiredLevel: $requiredLevel, ')
          ..write('control: $control, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    ownerPrincipalId,
    name,
    description,
    scopeKind,
    scopeId,
    options,
    requiredLevel,
    control,
    version,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is CommandRow &&
          other.id == this.id &&
          other.ownerPrincipalId == this.ownerPrincipalId &&
          other.name == this.name &&
          other.description == this.description &&
          other.scopeKind == this.scopeKind &&
          other.scopeId == this.scopeId &&
          other.options == this.options &&
          other.requiredLevel == this.requiredLevel &&
          other.control == this.control &&
          other.version == this.version);
}

class CommandsCompanion extends UpdateCompanion<CommandRow> {
  final Value<String> id;
  final Value<String> ownerPrincipalId;
  final Value<String> name;
  final Value<String> description;
  final Value<String> scopeKind;
  final Value<String?> scopeId;
  final Value<String> options;
  final Value<String> requiredLevel;
  final Value<bool> control;
  final Value<int> version;
  final Value<int> rowid;
  const CommandsCompanion({
    this.id = const Value.absent(),
    this.ownerPrincipalId = const Value.absent(),
    this.name = const Value.absent(),
    this.description = const Value.absent(),
    this.scopeKind = const Value.absent(),
    this.scopeId = const Value.absent(),
    this.options = const Value.absent(),
    this.requiredLevel = const Value.absent(),
    this.control = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  CommandsCompanion.insert({
    required String id,
    required String ownerPrincipalId,
    required String name,
    required String description,
    required String scopeKind,
    this.scopeId = const Value.absent(),
    required String options,
    required String requiredLevel,
    required bool control,
    required int version,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       ownerPrincipalId = Value(ownerPrincipalId),
       name = Value(name),
       description = Value(description),
       scopeKind = Value(scopeKind),
       options = Value(options),
       requiredLevel = Value(requiredLevel),
       control = Value(control),
       version = Value(version);
  static Insertable<CommandRow> custom({
    Expression<String>? id,
    Expression<String>? ownerPrincipalId,
    Expression<String>? name,
    Expression<String>? description,
    Expression<String>? scopeKind,
    Expression<String>? scopeId,
    Expression<String>? options,
    Expression<String>? requiredLevel,
    Expression<bool>? control,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (ownerPrincipalId != null) 'owner_principal_id': ownerPrincipalId,
      if (name != null) 'name': name,
      if (description != null) 'description': description,
      if (scopeKind != null) 'scope_kind': scopeKind,
      if (scopeId != null) 'scope_id': scopeId,
      if (options != null) 'options': options,
      if (requiredLevel != null) 'required_level': requiredLevel,
      if (control != null) 'control': control,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  CommandsCompanion copyWith({
    Value<String>? id,
    Value<String>? ownerPrincipalId,
    Value<String>? name,
    Value<String>? description,
    Value<String>? scopeKind,
    Value<String?>? scopeId,
    Value<String>? options,
    Value<String>? requiredLevel,
    Value<bool>? control,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return CommandsCompanion(
      id: id ?? this.id,
      ownerPrincipalId: ownerPrincipalId ?? this.ownerPrincipalId,
      name: name ?? this.name,
      description: description ?? this.description,
      scopeKind: scopeKind ?? this.scopeKind,
      scopeId: scopeId ?? this.scopeId,
      options: options ?? this.options,
      requiredLevel: requiredLevel ?? this.requiredLevel,
      control: control ?? this.control,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (ownerPrincipalId.present) {
      map['owner_principal_id'] = Variable<String>(ownerPrincipalId.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (description.present) {
      map['description'] = Variable<String>(description.value);
    }
    if (scopeKind.present) {
      map['scope_kind'] = Variable<String>(scopeKind.value);
    }
    if (scopeId.present) {
      map['scope_id'] = Variable<String>(scopeId.value);
    }
    if (options.present) {
      map['options'] = Variable<String>(options.value);
    }
    if (requiredLevel.present) {
      map['required_level'] = Variable<String>(requiredLevel.value);
    }
    if (control.present) {
      map['control'] = Variable<bool>(control.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('CommandsCompanion(')
          ..write('id: $id, ')
          ..write('ownerPrincipalId: $ownerPrincipalId, ')
          ..write('name: $name, ')
          ..write('description: $description, ')
          ..write('scopeKind: $scopeKind, ')
          ..write('scopeId: $scopeId, ')
          ..write('options: $options, ')
          ..write('requiredLevel: $requiredLevel, ')
          ..write('control: $control, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ReadStatesTable extends ReadStates
    with TableInfo<$ReadStatesTable, ReadStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ReadStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _lastReadSeqMeta = const VerificationMeta(
    'lastReadSeq',
  );
  @override
  late final GeneratedColumn<int> lastReadSeq = GeneratedColumn<int>(
    'last_read_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _mentionCountMeta = const VerificationMeta(
    'mentionCount',
  );
  @override
  late final GeneratedColumn<int> mentionCount = GeneratedColumn<int>(
    'mention_count',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _unreadCountMeta = const VerificationMeta(
    'unreadCount',
  );
  @override
  late final GeneratedColumn<int> unreadCount = GeneratedColumn<int>(
    'unread_count',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedByDeviceIdMeta = const VerificationMeta(
    'updatedByDeviceId',
  );
  @override
  late final GeneratedColumn<String> updatedByDeviceId =
      GeneratedColumn<String>(
        'updated_by_device_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    threadId,
    channelId,
    lastReadSeq,
    mentionCount,
    unreadCount,
    version,
    updatedByDeviceId,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'read_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<ReadStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('last_read_seq')) {
      context.handle(
        _lastReadSeqMeta,
        lastReadSeq.isAcceptableOrUnknown(
          data['last_read_seq']!,
          _lastReadSeqMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_lastReadSeqMeta);
    }
    if (data.containsKey('mention_count')) {
      context.handle(
        _mentionCountMeta,
        mentionCount.isAcceptableOrUnknown(
          data['mention_count']!,
          _mentionCountMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_mentionCountMeta);
    }
    if (data.containsKey('unread_count')) {
      context.handle(
        _unreadCountMeta,
        unreadCount.isAcceptableOrUnknown(
          data['unread_count']!,
          _unreadCountMeta,
        ),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('updated_by_device_id')) {
      context.handle(
        _updatedByDeviceIdMeta,
        updatedByDeviceId.isAcceptableOrUnknown(
          data['updated_by_device_id']!,
          _updatedByDeviceIdMeta,
        ),
      );
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {threadId};
  @override
  ReadStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ReadStateRow(
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      lastReadSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}last_read_seq'],
      )!,
      mentionCount: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}mention_count'],
      )!,
      unreadCount: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}unread_count'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      updatedByDeviceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}updated_by_device_id'],
      ),
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      ),
    );
  }

  @override
  $ReadStatesTable createAlias(String alias) {
    return $ReadStatesTable(attachedDatabase, alias);
  }
}

class ReadStateRow extends DataClass implements Insertable<ReadStateRow> {
  /// 03 `read_states.thread_id`.
  final String threadId;

  /// 03 `read_states.channel_id`.
  final String channelId;

  /// 03 `read_states.last_read_seq`.
  final int lastReadSeq;

  /// API `ReadState.mention_count`.
  final int mentionCount;

  /// API `UnreadThread.unread_count`, where delivered.
  final int? unreadCount;

  /// 03 `read_states.version`.
  final int version;

  /// 03 `read_states.updated_by_device_id`.
  final String? updatedByDeviceId;

  /// 03 `read_states.updated_at`.
  final DateTime? updatedAt;
  const ReadStateRow({
    required this.threadId,
    required this.channelId,
    required this.lastReadSeq,
    required this.mentionCount,
    this.unreadCount,
    required this.version,
    this.updatedByDeviceId,
    this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    map['last_read_seq'] = Variable<int>(lastReadSeq);
    map['mention_count'] = Variable<int>(mentionCount);
    if (!nullToAbsent || unreadCount != null) {
      map['unread_count'] = Variable<int>(unreadCount);
    }
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || updatedByDeviceId != null) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId);
    }
    if (!nullToAbsent || updatedAt != null) {
      map['updated_at'] = Variable<DateTime>(updatedAt);
    }
    return map;
  }

  ReadStatesCompanion toCompanion(bool nullToAbsent) {
    return ReadStatesCompanion(
      threadId: Value(threadId),
      channelId: Value(channelId),
      lastReadSeq: Value(lastReadSeq),
      mentionCount: Value(mentionCount),
      unreadCount: unreadCount == null && nullToAbsent
          ? const Value.absent()
          : Value(unreadCount),
      version: Value(version),
      updatedByDeviceId: updatedByDeviceId == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedByDeviceId),
      updatedAt: updatedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedAt),
    );
  }

  factory ReadStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ReadStateRow(
      threadId: serializer.fromJson<String>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
      lastReadSeq: serializer.fromJson<int>(json['lastReadSeq']),
      mentionCount: serializer.fromJson<int>(json['mentionCount']),
      unreadCount: serializer.fromJson<int?>(json['unreadCount']),
      version: serializer.fromJson<int>(json['version']),
      updatedByDeviceId: serializer.fromJson<String?>(
        json['updatedByDeviceId'],
      ),
      updatedAt: serializer.fromJson<DateTime?>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'threadId': serializer.toJson<String>(threadId),
      'channelId': serializer.toJson<String>(channelId),
      'lastReadSeq': serializer.toJson<int>(lastReadSeq),
      'mentionCount': serializer.toJson<int>(mentionCount),
      'unreadCount': serializer.toJson<int?>(unreadCount),
      'version': serializer.toJson<int>(version),
      'updatedByDeviceId': serializer.toJson<String?>(updatedByDeviceId),
      'updatedAt': serializer.toJson<DateTime?>(updatedAt),
    };
  }

  ReadStateRow copyWith({
    String? threadId,
    String? channelId,
    int? lastReadSeq,
    int? mentionCount,
    Value<int?> unreadCount = const Value.absent(),
    int? version,
    Value<String?> updatedByDeviceId = const Value.absent(),
    Value<DateTime?> updatedAt = const Value.absent(),
  }) => ReadStateRow(
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
    lastReadSeq: lastReadSeq ?? this.lastReadSeq,
    mentionCount: mentionCount ?? this.mentionCount,
    unreadCount: unreadCount.present ? unreadCount.value : this.unreadCount,
    version: version ?? this.version,
    updatedByDeviceId: updatedByDeviceId.present
        ? updatedByDeviceId.value
        : this.updatedByDeviceId,
    updatedAt: updatedAt.present ? updatedAt.value : this.updatedAt,
  );
  ReadStateRow copyWithCompanion(ReadStatesCompanion data) {
    return ReadStateRow(
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      lastReadSeq: data.lastReadSeq.present
          ? data.lastReadSeq.value
          : this.lastReadSeq,
      mentionCount: data.mentionCount.present
          ? data.mentionCount.value
          : this.mentionCount,
      unreadCount: data.unreadCount.present
          ? data.unreadCount.value
          : this.unreadCount,
      version: data.version.present ? data.version.value : this.version,
      updatedByDeviceId: data.updatedByDeviceId.present
          ? data.updatedByDeviceId.value
          : this.updatedByDeviceId,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ReadStateRow(')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('lastReadSeq: $lastReadSeq, ')
          ..write('mentionCount: $mentionCount, ')
          ..write('unreadCount: $unreadCount, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    threadId,
    channelId,
    lastReadSeq,
    mentionCount,
    unreadCount,
    version,
    updatedByDeviceId,
    updatedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ReadStateRow &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.lastReadSeq == this.lastReadSeq &&
          other.mentionCount == this.mentionCount &&
          other.unreadCount == this.unreadCount &&
          other.version == this.version &&
          other.updatedByDeviceId == this.updatedByDeviceId &&
          other.updatedAt == this.updatedAt);
}

class ReadStatesCompanion extends UpdateCompanion<ReadStateRow> {
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<int> lastReadSeq;
  final Value<int> mentionCount;
  final Value<int?> unreadCount;
  final Value<int> version;
  final Value<String?> updatedByDeviceId;
  final Value<DateTime?> updatedAt;
  final Value<int> rowid;
  const ReadStatesCompanion({
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.lastReadSeq = const Value.absent(),
    this.mentionCount = const Value.absent(),
    this.unreadCount = const Value.absent(),
    this.version = const Value.absent(),
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ReadStatesCompanion.insert({
    required String threadId,
    required String channelId,
    required int lastReadSeq,
    required int mentionCount,
    this.unreadCount = const Value.absent(),
    required int version,
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : threadId = Value(threadId),
       channelId = Value(channelId),
       lastReadSeq = Value(lastReadSeq),
       mentionCount = Value(mentionCount),
       version = Value(version);
  static Insertable<ReadStateRow> custom({
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<int>? lastReadSeq,
    Expression<int>? mentionCount,
    Expression<int>? unreadCount,
    Expression<int>? version,
    Expression<String>? updatedByDeviceId,
    Expression<DateTime>? updatedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (lastReadSeq != null) 'last_read_seq': lastReadSeq,
      if (mentionCount != null) 'mention_count': mentionCount,
      if (unreadCount != null) 'unread_count': unreadCount,
      if (version != null) 'version': version,
      if (updatedByDeviceId != null) 'updated_by_device_id': updatedByDeviceId,
      if (updatedAt != null) 'updated_at': updatedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ReadStatesCompanion copyWith({
    Value<String>? threadId,
    Value<String>? channelId,
    Value<int>? lastReadSeq,
    Value<int>? mentionCount,
    Value<int?>? unreadCount,
    Value<int>? version,
    Value<String?>? updatedByDeviceId,
    Value<DateTime?>? updatedAt,
    Value<int>? rowid,
  }) {
    return ReadStatesCompanion(
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      lastReadSeq: lastReadSeq ?? this.lastReadSeq,
      mentionCount: mentionCount ?? this.mentionCount,
      unreadCount: unreadCount ?? this.unreadCount,
      version: version ?? this.version,
      updatedByDeviceId: updatedByDeviceId ?? this.updatedByDeviceId,
      updatedAt: updatedAt ?? this.updatedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (lastReadSeq.present) {
      map['last_read_seq'] = Variable<int>(lastReadSeq.value);
    }
    if (mentionCount.present) {
      map['mention_count'] = Variable<int>(mentionCount.value);
    }
    if (unreadCount.present) {
      map['unread_count'] = Variable<int>(unreadCount.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (updatedByDeviceId.present) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ReadStatesCompanion(')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('lastReadSeq: $lastReadSeq, ')
          ..write('mentionCount: $mentionCount, ')
          ..write('unreadCount: $unreadCount, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $DraftsTable extends Drafts with TableInfo<$DraftsTable, DraftRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $DraftsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _contentMdMeta = const VerificationMeta(
    'contentMd',
  );
  @override
  late final GeneratedColumn<String> contentMd = GeneratedColumn<String>(
    'content_md',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _replyToMessageIdMeta = const VerificationMeta(
    'replyToMessageId',
  );
  @override
  late final GeneratedColumn<String> replyToMessageId = GeneratedColumn<String>(
    'reply_to_message_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _fileIdsMeta = const VerificationMeta(
    'fileIds',
  );
  @override
  late final GeneratedColumn<String> fileIds = GeneratedColumn<String>(
    'file_ids',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedByDeviceIdMeta = const VerificationMeta(
    'updatedByDeviceId',
  );
  @override
  late final GeneratedColumn<String> updatedByDeviceId =
      GeneratedColumn<String>(
        'updated_by_device_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    threadId,
    channelId,
    contentMd,
    replyToMessageId,
    fileIds,
    version,
    updatedByDeviceId,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'drafts';
  @override
  VerificationContext validateIntegrity(
    Insertable<DraftRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('content_md')) {
      context.handle(
        _contentMdMeta,
        contentMd.isAcceptableOrUnknown(data['content_md']!, _contentMdMeta),
      );
    } else if (isInserting) {
      context.missing(_contentMdMeta);
    }
    if (data.containsKey('reply_to_message_id')) {
      context.handle(
        _replyToMessageIdMeta,
        replyToMessageId.isAcceptableOrUnknown(
          data['reply_to_message_id']!,
          _replyToMessageIdMeta,
        ),
      );
    }
    if (data.containsKey('file_ids')) {
      context.handle(
        _fileIdsMeta,
        fileIds.isAcceptableOrUnknown(data['file_ids']!, _fileIdsMeta),
      );
    } else if (isInserting) {
      context.missing(_fileIdsMeta);
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('updated_by_device_id')) {
      context.handle(
        _updatedByDeviceIdMeta,
        updatedByDeviceId.isAcceptableOrUnknown(
          data['updated_by_device_id']!,
          _updatedByDeviceIdMeta,
        ),
      );
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  DraftRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return DraftRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      ),
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      contentMd: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}content_md'],
      )!,
      replyToMessageId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}reply_to_message_id'],
      ),
      fileIds: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}file_ids'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      updatedByDeviceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}updated_by_device_id'],
      ),
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      ),
    );
  }

  @override
  $DraftsTable createAlias(String alias) {
    return $DraftsTable(attachedDatabase, alias);
  }
}

class DraftRow extends DataClass implements Insertable<DraftRow> {
  /// 03 `drafts.id`.
  final String id;

  /// 03 `drafts.thread_id`; null for a new forum post.
  final String? threadId;

  /// 03 `drafts.channel_id`.
  final String channelId;

  /// 03 `drafts.content_md`.
  final String contentMd;

  /// 03 `drafts.reply_to_message_id`.
  final String? replyToMessageId;

  /// 03 `drafts.file_ids` as a JSON array.
  final String fileIds;

  /// 03 `drafts.version`.
  final int version;

  /// 03 `drafts.updated_by_device_id`.
  final String? updatedByDeviceId;

  /// 03 `drafts.updated_at`.
  final DateTime? updatedAt;
  const DraftRow({
    required this.id,
    this.threadId,
    required this.channelId,
    required this.contentMd,
    this.replyToMessageId,
    required this.fileIds,
    required this.version,
    this.updatedByDeviceId,
    this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    if (!nullToAbsent || threadId != null) {
      map['thread_id'] = Variable<String>(threadId);
    }
    map['channel_id'] = Variable<String>(channelId);
    map['content_md'] = Variable<String>(contentMd);
    if (!nullToAbsent || replyToMessageId != null) {
      map['reply_to_message_id'] = Variable<String>(replyToMessageId);
    }
    map['file_ids'] = Variable<String>(fileIds);
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || updatedByDeviceId != null) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId);
    }
    if (!nullToAbsent || updatedAt != null) {
      map['updated_at'] = Variable<DateTime>(updatedAt);
    }
    return map;
  }

  DraftsCompanion toCompanion(bool nullToAbsent) {
    return DraftsCompanion(
      id: Value(id),
      threadId: threadId == null && nullToAbsent
          ? const Value.absent()
          : Value(threadId),
      channelId: Value(channelId),
      contentMd: Value(contentMd),
      replyToMessageId: replyToMessageId == null && nullToAbsent
          ? const Value.absent()
          : Value(replyToMessageId),
      fileIds: Value(fileIds),
      version: Value(version),
      updatedByDeviceId: updatedByDeviceId == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedByDeviceId),
      updatedAt: updatedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedAt),
    );
  }

  factory DraftRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return DraftRow(
      id: serializer.fromJson<String>(json['id']),
      threadId: serializer.fromJson<String?>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
      contentMd: serializer.fromJson<String>(json['contentMd']),
      replyToMessageId: serializer.fromJson<String?>(json['replyToMessageId']),
      fileIds: serializer.fromJson<String>(json['fileIds']),
      version: serializer.fromJson<int>(json['version']),
      updatedByDeviceId: serializer.fromJson<String?>(
        json['updatedByDeviceId'],
      ),
      updatedAt: serializer.fromJson<DateTime?>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'threadId': serializer.toJson<String?>(threadId),
      'channelId': serializer.toJson<String>(channelId),
      'contentMd': serializer.toJson<String>(contentMd),
      'replyToMessageId': serializer.toJson<String?>(replyToMessageId),
      'fileIds': serializer.toJson<String>(fileIds),
      'version': serializer.toJson<int>(version),
      'updatedByDeviceId': serializer.toJson<String?>(updatedByDeviceId),
      'updatedAt': serializer.toJson<DateTime?>(updatedAt),
    };
  }

  DraftRow copyWith({
    String? id,
    Value<String?> threadId = const Value.absent(),
    String? channelId,
    String? contentMd,
    Value<String?> replyToMessageId = const Value.absent(),
    String? fileIds,
    int? version,
    Value<String?> updatedByDeviceId = const Value.absent(),
    Value<DateTime?> updatedAt = const Value.absent(),
  }) => DraftRow(
    id: id ?? this.id,
    threadId: threadId.present ? threadId.value : this.threadId,
    channelId: channelId ?? this.channelId,
    contentMd: contentMd ?? this.contentMd,
    replyToMessageId: replyToMessageId.present
        ? replyToMessageId.value
        : this.replyToMessageId,
    fileIds: fileIds ?? this.fileIds,
    version: version ?? this.version,
    updatedByDeviceId: updatedByDeviceId.present
        ? updatedByDeviceId.value
        : this.updatedByDeviceId,
    updatedAt: updatedAt.present ? updatedAt.value : this.updatedAt,
  );
  DraftRow copyWithCompanion(DraftsCompanion data) {
    return DraftRow(
      id: data.id.present ? data.id.value : this.id,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      contentMd: data.contentMd.present ? data.contentMd.value : this.contentMd,
      replyToMessageId: data.replyToMessageId.present
          ? data.replyToMessageId.value
          : this.replyToMessageId,
      fileIds: data.fileIds.present ? data.fileIds.value : this.fileIds,
      version: data.version.present ? data.version.value : this.version,
      updatedByDeviceId: data.updatedByDeviceId.present
          ? data.updatedByDeviceId.value
          : this.updatedByDeviceId,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('DraftRow(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('contentMd: $contentMd, ')
          ..write('replyToMessageId: $replyToMessageId, ')
          ..write('fileIds: $fileIds, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    threadId,
    channelId,
    contentMd,
    replyToMessageId,
    fileIds,
    version,
    updatedByDeviceId,
    updatedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is DraftRow &&
          other.id == this.id &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.contentMd == this.contentMd &&
          other.replyToMessageId == this.replyToMessageId &&
          other.fileIds == this.fileIds &&
          other.version == this.version &&
          other.updatedByDeviceId == this.updatedByDeviceId &&
          other.updatedAt == this.updatedAt);
}

class DraftsCompanion extends UpdateCompanion<DraftRow> {
  final Value<String> id;
  final Value<String?> threadId;
  final Value<String> channelId;
  final Value<String> contentMd;
  final Value<String?> replyToMessageId;
  final Value<String> fileIds;
  final Value<int> version;
  final Value<String?> updatedByDeviceId;
  final Value<DateTime?> updatedAt;
  final Value<int> rowid;
  const DraftsCompanion({
    this.id = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.contentMd = const Value.absent(),
    this.replyToMessageId = const Value.absent(),
    this.fileIds = const Value.absent(),
    this.version = const Value.absent(),
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  DraftsCompanion.insert({
    required String id,
    this.threadId = const Value.absent(),
    required String channelId,
    required String contentMd,
    this.replyToMessageId = const Value.absent(),
    required String fileIds,
    required int version,
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       channelId = Value(channelId),
       contentMd = Value(contentMd),
       fileIds = Value(fileIds),
       version = Value(version);
  static Insertable<DraftRow> custom({
    Expression<String>? id,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<String>? contentMd,
    Expression<String>? replyToMessageId,
    Expression<String>? fileIds,
    Expression<int>? version,
    Expression<String>? updatedByDeviceId,
    Expression<DateTime>? updatedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (contentMd != null) 'content_md': contentMd,
      if (replyToMessageId != null) 'reply_to_message_id': replyToMessageId,
      if (fileIds != null) 'file_ids': fileIds,
      if (version != null) 'version': version,
      if (updatedByDeviceId != null) 'updated_by_device_id': updatedByDeviceId,
      if (updatedAt != null) 'updated_at': updatedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  DraftsCompanion copyWith({
    Value<String>? id,
    Value<String?>? threadId,
    Value<String>? channelId,
    Value<String>? contentMd,
    Value<String?>? replyToMessageId,
    Value<String>? fileIds,
    Value<int>? version,
    Value<String?>? updatedByDeviceId,
    Value<DateTime?>? updatedAt,
    Value<int>? rowid,
  }) {
    return DraftsCompanion(
      id: id ?? this.id,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      contentMd: contentMd ?? this.contentMd,
      replyToMessageId: replyToMessageId ?? this.replyToMessageId,
      fileIds: fileIds ?? this.fileIds,
      version: version ?? this.version,
      updatedByDeviceId: updatedByDeviceId ?? this.updatedByDeviceId,
      updatedAt: updatedAt ?? this.updatedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (contentMd.present) {
      map['content_md'] = Variable<String>(contentMd.value);
    }
    if (replyToMessageId.present) {
      map['reply_to_message_id'] = Variable<String>(replyToMessageId.value);
    }
    if (fileIds.present) {
      map['file_ids'] = Variable<String>(fileIds.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (updatedByDeviceId.present) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('DraftsCompanion(')
          ..write('id: $id, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('contentMd: $contentMd, ')
          ..write('replyToMessageId: $replyToMessageId, ')
          ..write('fileIds: $fileIds, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $UserSettingsTable extends UserSettings
    with TableInfo<$UserSettingsTable, UserSettingRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $UserSettingsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _keyMeta = const VerificationMeta('key');
  @override
  late final GeneratedColumn<String> key = GeneratedColumn<String>(
    'key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _valueMeta = const VerificationMeta('value');
  @override
  late final GeneratedColumn<String> value = GeneratedColumn<String>(
    'value',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _updatedByDeviceIdMeta = const VerificationMeta(
    'updatedByDeviceId',
  );
  @override
  late final GeneratedColumn<String> updatedByDeviceId =
      GeneratedColumn<String>(
        'updated_by_device_id',
        aliasedName,
        true,
        type: DriftSqlType.string,
        requiredDuringInsert: false,
      );
  static const VerificationMeta _updatedAtMeta = const VerificationMeta(
    'updatedAt',
  );
  @override
  late final GeneratedColumn<DateTime> updatedAt = GeneratedColumn<DateTime>(
    'updated_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    key,
    value,
    version,
    updatedByDeviceId,
    updatedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'user_settings';
  @override
  VerificationContext validateIntegrity(
    Insertable<UserSettingRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('key')) {
      context.handle(
        _keyMeta,
        key.isAcceptableOrUnknown(data['key']!, _keyMeta),
      );
    } else if (isInserting) {
      context.missing(_keyMeta);
    }
    if (data.containsKey('value')) {
      context.handle(
        _valueMeta,
        value.isAcceptableOrUnknown(data['value']!, _valueMeta),
      );
    } else if (isInserting) {
      context.missing(_valueMeta);
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    if (data.containsKey('updated_by_device_id')) {
      context.handle(
        _updatedByDeviceIdMeta,
        updatedByDeviceId.isAcceptableOrUnknown(
          data['updated_by_device_id']!,
          _updatedByDeviceIdMeta,
        ),
      );
    }
    if (data.containsKey('updated_at')) {
      context.handle(
        _updatedAtMeta,
        updatedAt.isAcceptableOrUnknown(data['updated_at']!, _updatedAtMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {key};
  @override
  UserSettingRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return UserSettingRow(
      key: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}key'],
      )!,
      value: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}value'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
      updatedByDeviceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}updated_by_device_id'],
      ),
      updatedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}updated_at'],
      ),
    );
  }

  @override
  $UserSettingsTable createAlias(String alias) {
    return $UserSettingsTable(attachedDatabase, alias);
  }
}

class UserSettingRow extends DataClass implements Insertable<UserSettingRow> {
  /// 03 `user_settings.key`.
  final String key;

  /// 03 `user_settings.value` as JSON text.
  final String value;

  /// 03 `user_settings.version`.
  final int version;

  /// 03 `user_settings.updated_by_device_id`.
  final String? updatedByDeviceId;

  /// 03 `user_settings.updated_at`.
  final DateTime? updatedAt;
  const UserSettingRow({
    required this.key,
    required this.value,
    required this.version,
    this.updatedByDeviceId,
    this.updatedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['key'] = Variable<String>(key);
    map['value'] = Variable<String>(value);
    map['version'] = Variable<int>(version);
    if (!nullToAbsent || updatedByDeviceId != null) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId);
    }
    if (!nullToAbsent || updatedAt != null) {
      map['updated_at'] = Variable<DateTime>(updatedAt);
    }
    return map;
  }

  UserSettingsCompanion toCompanion(bool nullToAbsent) {
    return UserSettingsCompanion(
      key: Value(key),
      value: Value(value),
      version: Value(version),
      updatedByDeviceId: updatedByDeviceId == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedByDeviceId),
      updatedAt: updatedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(updatedAt),
    );
  }

  factory UserSettingRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return UserSettingRow(
      key: serializer.fromJson<String>(json['key']),
      value: serializer.fromJson<String>(json['value']),
      version: serializer.fromJson<int>(json['version']),
      updatedByDeviceId: serializer.fromJson<String?>(
        json['updatedByDeviceId'],
      ),
      updatedAt: serializer.fromJson<DateTime?>(json['updatedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'key': serializer.toJson<String>(key),
      'value': serializer.toJson<String>(value),
      'version': serializer.toJson<int>(version),
      'updatedByDeviceId': serializer.toJson<String?>(updatedByDeviceId),
      'updatedAt': serializer.toJson<DateTime?>(updatedAt),
    };
  }

  UserSettingRow copyWith({
    String? key,
    String? value,
    int? version,
    Value<String?> updatedByDeviceId = const Value.absent(),
    Value<DateTime?> updatedAt = const Value.absent(),
  }) => UserSettingRow(
    key: key ?? this.key,
    value: value ?? this.value,
    version: version ?? this.version,
    updatedByDeviceId: updatedByDeviceId.present
        ? updatedByDeviceId.value
        : this.updatedByDeviceId,
    updatedAt: updatedAt.present ? updatedAt.value : this.updatedAt,
  );
  UserSettingRow copyWithCompanion(UserSettingsCompanion data) {
    return UserSettingRow(
      key: data.key.present ? data.key.value : this.key,
      value: data.value.present ? data.value.value : this.value,
      version: data.version.present ? data.version.value : this.version,
      updatedByDeviceId: data.updatedByDeviceId.present
          ? data.updatedByDeviceId.value
          : this.updatedByDeviceId,
      updatedAt: data.updatedAt.present ? data.updatedAt.value : this.updatedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('UserSettingRow(')
          ..write('key: $key, ')
          ..write('value: $value, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(key, value, version, updatedByDeviceId, updatedAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is UserSettingRow &&
          other.key == this.key &&
          other.value == this.value &&
          other.version == this.version &&
          other.updatedByDeviceId == this.updatedByDeviceId &&
          other.updatedAt == this.updatedAt);
}

class UserSettingsCompanion extends UpdateCompanion<UserSettingRow> {
  final Value<String> key;
  final Value<String> value;
  final Value<int> version;
  final Value<String?> updatedByDeviceId;
  final Value<DateTime?> updatedAt;
  final Value<int> rowid;
  const UserSettingsCompanion({
    this.key = const Value.absent(),
    this.value = const Value.absent(),
    this.version = const Value.absent(),
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  UserSettingsCompanion.insert({
    required String key,
    required String value,
    required int version,
    this.updatedByDeviceId = const Value.absent(),
    this.updatedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : key = Value(key),
       value = Value(value),
       version = Value(version);
  static Insertable<UserSettingRow> custom({
    Expression<String>? key,
    Expression<String>? value,
    Expression<int>? version,
    Expression<String>? updatedByDeviceId,
    Expression<DateTime>? updatedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (key != null) 'key': key,
      if (value != null) 'value': value,
      if (version != null) 'version': version,
      if (updatedByDeviceId != null) 'updated_by_device_id': updatedByDeviceId,
      if (updatedAt != null) 'updated_at': updatedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  UserSettingsCompanion copyWith({
    Value<String>? key,
    Value<String>? value,
    Value<int>? version,
    Value<String?>? updatedByDeviceId,
    Value<DateTime?>? updatedAt,
    Value<int>? rowid,
  }) {
    return UserSettingsCompanion(
      key: key ?? this.key,
      value: value ?? this.value,
      version: version ?? this.version,
      updatedByDeviceId: updatedByDeviceId ?? this.updatedByDeviceId,
      updatedAt: updatedAt ?? this.updatedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (key.present) {
      map['key'] = Variable<String>(key.value);
    }
    if (value.present) {
      map['value'] = Variable<String>(value.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (updatedByDeviceId.present) {
      map['updated_by_device_id'] = Variable<String>(updatedByDeviceId.value);
    }
    if (updatedAt.present) {
      map['updated_at'] = Variable<DateTime>(updatedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('UserSettingsCompanion(')
          ..write('key: $key, ')
          ..write('value: $value, ')
          ..write('version: $version, ')
          ..write('updatedByDeviceId: $updatedByDeviceId, ')
          ..write('updatedAt: $updatedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $NotificationPreferencesTable extends NotificationPreferences
    with TableInfo<$NotificationPreferencesTable, NotificationPreferenceRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $NotificationPreferencesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _targetKindMeta = const VerificationMeta(
    'targetKind',
  );
  @override
  late final GeneratedColumn<String> targetKind = GeneratedColumn<String>(
    'target_kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _targetIdMeta = const VerificationMeta(
    'targetId',
  );
  @override
  late final GeneratedColumn<String> targetId = GeneratedColumn<String>(
    'target_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _levelMeta = const VerificationMeta('level');
  @override
  late final GeneratedColumn<String> level = GeneratedColumn<String>(
    'level',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _mutedUntilMeta = const VerificationMeta(
    'mutedUntil',
  );
  @override
  late final GeneratedColumn<DateTime> mutedUntil = GeneratedColumn<DateTime>(
    'muted_until',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    targetKind,
    targetId,
    level,
    mutedUntil,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'notification_preferences';
  @override
  VerificationContext validateIntegrity(
    Insertable<NotificationPreferenceRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('target_kind')) {
      context.handle(
        _targetKindMeta,
        targetKind.isAcceptableOrUnknown(data['target_kind']!, _targetKindMeta),
      );
    } else if (isInserting) {
      context.missing(_targetKindMeta);
    }
    if (data.containsKey('target_id')) {
      context.handle(
        _targetIdMeta,
        targetId.isAcceptableOrUnknown(data['target_id']!, _targetIdMeta),
      );
    } else if (isInserting) {
      context.missing(_targetIdMeta);
    }
    if (data.containsKey('level')) {
      context.handle(
        _levelMeta,
        level.isAcceptableOrUnknown(data['level']!, _levelMeta),
      );
    } else if (isInserting) {
      context.missing(_levelMeta);
    }
    if (data.containsKey('muted_until')) {
      context.handle(
        _mutedUntilMeta,
        mutedUntil.isAcceptableOrUnknown(data['muted_until']!, _mutedUntilMeta),
      );
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {targetKind, targetId};
  @override
  NotificationPreferenceRow map(
    Map<String, dynamic> data, {
    String? tablePrefix,
  }) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return NotificationPreferenceRow(
      targetKind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_kind'],
      )!,
      targetId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_id'],
      )!,
      level: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}level'],
      )!,
      mutedUntil: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}muted_until'],
      ),
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $NotificationPreferencesTable createAlias(String alias) {
    return $NotificationPreferencesTable(attachedDatabase, alias);
  }
}

class NotificationPreferenceRow extends DataClass
    implements Insertable<NotificationPreferenceRow> {
  /// 03 `notification_preferences.target_kind`.
  final String targetKind;

  /// 03 `notification_preferences.target_id`.
  final String targetId;

  /// 03 `notification_preferences.level`.
  final String level;

  /// 03 `notification_preferences.muted_until`.
  final DateTime? mutedUntil;

  /// 03 `notification_preferences.version`.
  final int version;
  const NotificationPreferenceRow({
    required this.targetKind,
    required this.targetId,
    required this.level,
    this.mutedUntil,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['target_kind'] = Variable<String>(targetKind);
    map['target_id'] = Variable<String>(targetId);
    map['level'] = Variable<String>(level);
    if (!nullToAbsent || mutedUntil != null) {
      map['muted_until'] = Variable<DateTime>(mutedUntil);
    }
    map['version'] = Variable<int>(version);
    return map;
  }

  NotificationPreferencesCompanion toCompanion(bool nullToAbsent) {
    return NotificationPreferencesCompanion(
      targetKind: Value(targetKind),
      targetId: Value(targetId),
      level: Value(level),
      mutedUntil: mutedUntil == null && nullToAbsent
          ? const Value.absent()
          : Value(mutedUntil),
      version: Value(version),
    );
  }

  factory NotificationPreferenceRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return NotificationPreferenceRow(
      targetKind: serializer.fromJson<String>(json['targetKind']),
      targetId: serializer.fromJson<String>(json['targetId']),
      level: serializer.fromJson<String>(json['level']),
      mutedUntil: serializer.fromJson<DateTime?>(json['mutedUntil']),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'targetKind': serializer.toJson<String>(targetKind),
      'targetId': serializer.toJson<String>(targetId),
      'level': serializer.toJson<String>(level),
      'mutedUntil': serializer.toJson<DateTime?>(mutedUntil),
      'version': serializer.toJson<int>(version),
    };
  }

  NotificationPreferenceRow copyWith({
    String? targetKind,
    String? targetId,
    String? level,
    Value<DateTime?> mutedUntil = const Value.absent(),
    int? version,
  }) => NotificationPreferenceRow(
    targetKind: targetKind ?? this.targetKind,
    targetId: targetId ?? this.targetId,
    level: level ?? this.level,
    mutedUntil: mutedUntil.present ? mutedUntil.value : this.mutedUntil,
    version: version ?? this.version,
  );
  NotificationPreferenceRow copyWithCompanion(
    NotificationPreferencesCompanion data,
  ) {
    return NotificationPreferenceRow(
      targetKind: data.targetKind.present
          ? data.targetKind.value
          : this.targetKind,
      targetId: data.targetId.present ? data.targetId.value : this.targetId,
      level: data.level.present ? data.level.value : this.level,
      mutedUntil: data.mutedUntil.present
          ? data.mutedUntil.value
          : this.mutedUntil,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('NotificationPreferenceRow(')
          ..write('targetKind: $targetKind, ')
          ..write('targetId: $targetId, ')
          ..write('level: $level, ')
          ..write('mutedUntil: $mutedUntil, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(targetKind, targetId, level, mutedUntil, version);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is NotificationPreferenceRow &&
          other.targetKind == this.targetKind &&
          other.targetId == this.targetId &&
          other.level == this.level &&
          other.mutedUntil == this.mutedUntil &&
          other.version == this.version);
}

class NotificationPreferencesCompanion
    extends UpdateCompanion<NotificationPreferenceRow> {
  final Value<String> targetKind;
  final Value<String> targetId;
  final Value<String> level;
  final Value<DateTime?> mutedUntil;
  final Value<int> version;
  final Value<int> rowid;
  const NotificationPreferencesCompanion({
    this.targetKind = const Value.absent(),
    this.targetId = const Value.absent(),
    this.level = const Value.absent(),
    this.mutedUntil = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  NotificationPreferencesCompanion.insert({
    required String targetKind,
    required String targetId,
    required String level,
    this.mutedUntil = const Value.absent(),
    required int version,
    this.rowid = const Value.absent(),
  }) : targetKind = Value(targetKind),
       targetId = Value(targetId),
       level = Value(level),
       version = Value(version);
  static Insertable<NotificationPreferenceRow> custom({
    Expression<String>? targetKind,
    Expression<String>? targetId,
    Expression<String>? level,
    Expression<DateTime>? mutedUntil,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (targetKind != null) 'target_kind': targetKind,
      if (targetId != null) 'target_id': targetId,
      if (level != null) 'level': level,
      if (mutedUntil != null) 'muted_until': mutedUntil,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  NotificationPreferencesCompanion copyWith({
    Value<String>? targetKind,
    Value<String>? targetId,
    Value<String>? level,
    Value<DateTime?>? mutedUntil,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return NotificationPreferencesCompanion(
      targetKind: targetKind ?? this.targetKind,
      targetId: targetId ?? this.targetId,
      level: level ?? this.level,
      mutedUntil: mutedUntil ?? this.mutedUntil,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (targetKind.present) {
      map['target_kind'] = Variable<String>(targetKind.value);
    }
    if (targetId.present) {
      map['target_id'] = Variable<String>(targetId.value);
    }
    if (level.present) {
      map['level'] = Variable<String>(level.value);
    }
    if (mutedUntil.present) {
      map['muted_until'] = Variable<DateTime>(mutedUntil.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('NotificationPreferencesCompanion(')
          ..write('targetKind: $targetKind, ')
          ..write('targetId: $targetId, ')
          ..write('level: $level, ')
          ..write('mutedUntil: $mutedUntil, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $QuietHoursRulesTable extends QuietHoursRules
    with TableInfo<$QuietHoursRulesTable, QuietHoursRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $QuietHoursRulesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _weekdaysMeta = const VerificationMeta(
    'weekdays',
  );
  @override
  late final GeneratedColumn<int> weekdays = GeneratedColumn<int>(
    'weekdays',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _startLocalMeta = const VerificationMeta(
    'startLocal',
  );
  @override
  late final GeneratedColumn<String> startLocal = GeneratedColumn<String>(
    'start_local',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _endLocalMeta = const VerificationMeta(
    'endLocal',
  );
  @override
  late final GeneratedColumn<String> endLocal = GeneratedColumn<String>(
    'end_local',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _timeZoneMeta = const VerificationMeta(
    'timeZone',
  );
  @override
  late final GeneratedColumn<String> timeZone = GeneratedColumn<String>(
    'time_zone',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _enabledMeta = const VerificationMeta(
    'enabled',
  );
  @override
  late final GeneratedColumn<bool> enabled = GeneratedColumn<bool>(
    'enabled',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("enabled" IN (0, 1))',
    ),
  );
  static const VerificationMeta _versionMeta = const VerificationMeta(
    'version',
  );
  @override
  late final GeneratedColumn<int> version = GeneratedColumn<int>(
    'version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    weekdays,
    startLocal,
    endLocal,
    timeZone,
    enabled,
    version,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'quiet_hours';
  @override
  VerificationContext validateIntegrity(
    Insertable<QuietHoursRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('weekdays')) {
      context.handle(
        _weekdaysMeta,
        weekdays.isAcceptableOrUnknown(data['weekdays']!, _weekdaysMeta),
      );
    } else if (isInserting) {
      context.missing(_weekdaysMeta);
    }
    if (data.containsKey('start_local')) {
      context.handle(
        _startLocalMeta,
        startLocal.isAcceptableOrUnknown(data['start_local']!, _startLocalMeta),
      );
    } else if (isInserting) {
      context.missing(_startLocalMeta);
    }
    if (data.containsKey('end_local')) {
      context.handle(
        _endLocalMeta,
        endLocal.isAcceptableOrUnknown(data['end_local']!, _endLocalMeta),
      );
    } else if (isInserting) {
      context.missing(_endLocalMeta);
    }
    if (data.containsKey('time_zone')) {
      context.handle(
        _timeZoneMeta,
        timeZone.isAcceptableOrUnknown(data['time_zone']!, _timeZoneMeta),
      );
    }
    if (data.containsKey('enabled')) {
      context.handle(
        _enabledMeta,
        enabled.isAcceptableOrUnknown(data['enabled']!, _enabledMeta),
      );
    } else if (isInserting) {
      context.missing(_enabledMeta);
    }
    if (data.containsKey('version')) {
      context.handle(
        _versionMeta,
        version.isAcceptableOrUnknown(data['version']!, _versionMeta),
      );
    } else if (isInserting) {
      context.missing(_versionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  QuietHoursRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return QuietHoursRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      weekdays: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}weekdays'],
      )!,
      startLocal: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}start_local'],
      )!,
      endLocal: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}end_local'],
      )!,
      timeZone: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}time_zone'],
      ),
      enabled: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}enabled'],
      )!,
      version: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}version'],
      )!,
    );
  }

  @override
  $QuietHoursRulesTable createAlias(String alias) {
    return $QuietHoursRulesTable(attachedDatabase, alias);
  }
}

class QuietHoursRow extends DataClass implements Insertable<QuietHoursRow> {
  /// 03 `quiet_hours.id`.
  final String id;

  /// 03 `quiet_hours.weekdays`.
  final int weekdays;

  /// 03 `quiet_hours.start_local`.
  final String startLocal;

  /// 03 `quiet_hours.end_local`.
  final String endLocal;

  /// 03 `quiet_hours.time_zone`.
  final String? timeZone;

  /// 03 `quiet_hours.enabled`.
  final bool enabled;

  /// 03 `quiet_hours.version`.
  final int version;
  const QuietHoursRow({
    required this.id,
    required this.weekdays,
    required this.startLocal,
    required this.endLocal,
    this.timeZone,
    required this.enabled,
    required this.version,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['weekdays'] = Variable<int>(weekdays);
    map['start_local'] = Variable<String>(startLocal);
    map['end_local'] = Variable<String>(endLocal);
    if (!nullToAbsent || timeZone != null) {
      map['time_zone'] = Variable<String>(timeZone);
    }
    map['enabled'] = Variable<bool>(enabled);
    map['version'] = Variable<int>(version);
    return map;
  }

  QuietHoursRulesCompanion toCompanion(bool nullToAbsent) {
    return QuietHoursRulesCompanion(
      id: Value(id),
      weekdays: Value(weekdays),
      startLocal: Value(startLocal),
      endLocal: Value(endLocal),
      timeZone: timeZone == null && nullToAbsent
          ? const Value.absent()
          : Value(timeZone),
      enabled: Value(enabled),
      version: Value(version),
    );
  }

  factory QuietHoursRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return QuietHoursRow(
      id: serializer.fromJson<String>(json['id']),
      weekdays: serializer.fromJson<int>(json['weekdays']),
      startLocal: serializer.fromJson<String>(json['startLocal']),
      endLocal: serializer.fromJson<String>(json['endLocal']),
      timeZone: serializer.fromJson<String?>(json['timeZone']),
      enabled: serializer.fromJson<bool>(json['enabled']),
      version: serializer.fromJson<int>(json['version']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'weekdays': serializer.toJson<int>(weekdays),
      'startLocal': serializer.toJson<String>(startLocal),
      'endLocal': serializer.toJson<String>(endLocal),
      'timeZone': serializer.toJson<String?>(timeZone),
      'enabled': serializer.toJson<bool>(enabled),
      'version': serializer.toJson<int>(version),
    };
  }

  QuietHoursRow copyWith({
    String? id,
    int? weekdays,
    String? startLocal,
    String? endLocal,
    Value<String?> timeZone = const Value.absent(),
    bool? enabled,
    int? version,
  }) => QuietHoursRow(
    id: id ?? this.id,
    weekdays: weekdays ?? this.weekdays,
    startLocal: startLocal ?? this.startLocal,
    endLocal: endLocal ?? this.endLocal,
    timeZone: timeZone.present ? timeZone.value : this.timeZone,
    enabled: enabled ?? this.enabled,
    version: version ?? this.version,
  );
  QuietHoursRow copyWithCompanion(QuietHoursRulesCompanion data) {
    return QuietHoursRow(
      id: data.id.present ? data.id.value : this.id,
      weekdays: data.weekdays.present ? data.weekdays.value : this.weekdays,
      startLocal: data.startLocal.present
          ? data.startLocal.value
          : this.startLocal,
      endLocal: data.endLocal.present ? data.endLocal.value : this.endLocal,
      timeZone: data.timeZone.present ? data.timeZone.value : this.timeZone,
      enabled: data.enabled.present ? data.enabled.value : this.enabled,
      version: data.version.present ? data.version.value : this.version,
    );
  }

  @override
  String toString() {
    return (StringBuffer('QuietHoursRow(')
          ..write('id: $id, ')
          ..write('weekdays: $weekdays, ')
          ..write('startLocal: $startLocal, ')
          ..write('endLocal: $endLocal, ')
          ..write('timeZone: $timeZone, ')
          ..write('enabled: $enabled, ')
          ..write('version: $version')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    weekdays,
    startLocal,
    endLocal,
    timeZone,
    enabled,
    version,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is QuietHoursRow &&
          other.id == this.id &&
          other.weekdays == this.weekdays &&
          other.startLocal == this.startLocal &&
          other.endLocal == this.endLocal &&
          other.timeZone == this.timeZone &&
          other.enabled == this.enabled &&
          other.version == this.version);
}

class QuietHoursRulesCompanion extends UpdateCompanion<QuietHoursRow> {
  final Value<String> id;
  final Value<int> weekdays;
  final Value<String> startLocal;
  final Value<String> endLocal;
  final Value<String?> timeZone;
  final Value<bool> enabled;
  final Value<int> version;
  final Value<int> rowid;
  const QuietHoursRulesCompanion({
    this.id = const Value.absent(),
    this.weekdays = const Value.absent(),
    this.startLocal = const Value.absent(),
    this.endLocal = const Value.absent(),
    this.timeZone = const Value.absent(),
    this.enabled = const Value.absent(),
    this.version = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  QuietHoursRulesCompanion.insert({
    required String id,
    required int weekdays,
    required String startLocal,
    required String endLocal,
    this.timeZone = const Value.absent(),
    required bool enabled,
    required int version,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       weekdays = Value(weekdays),
       startLocal = Value(startLocal),
       endLocal = Value(endLocal),
       enabled = Value(enabled),
       version = Value(version);
  static Insertable<QuietHoursRow> custom({
    Expression<String>? id,
    Expression<int>? weekdays,
    Expression<String>? startLocal,
    Expression<String>? endLocal,
    Expression<String>? timeZone,
    Expression<bool>? enabled,
    Expression<int>? version,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (weekdays != null) 'weekdays': weekdays,
      if (startLocal != null) 'start_local': startLocal,
      if (endLocal != null) 'end_local': endLocal,
      if (timeZone != null) 'time_zone': timeZone,
      if (enabled != null) 'enabled': enabled,
      if (version != null) 'version': version,
      if (rowid != null) 'rowid': rowid,
    });
  }

  QuietHoursRulesCompanion copyWith({
    Value<String>? id,
    Value<int>? weekdays,
    Value<String>? startLocal,
    Value<String>? endLocal,
    Value<String?>? timeZone,
    Value<bool>? enabled,
    Value<int>? version,
    Value<int>? rowid,
  }) {
    return QuietHoursRulesCompanion(
      id: id ?? this.id,
      weekdays: weekdays ?? this.weekdays,
      startLocal: startLocal ?? this.startLocal,
      endLocal: endLocal ?? this.endLocal,
      timeZone: timeZone ?? this.timeZone,
      enabled: enabled ?? this.enabled,
      version: version ?? this.version,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (weekdays.present) {
      map['weekdays'] = Variable<int>(weekdays.value);
    }
    if (startLocal.present) {
      map['start_local'] = Variable<String>(startLocal.value);
    }
    if (endLocal.present) {
      map['end_local'] = Variable<String>(endLocal.value);
    }
    if (timeZone.present) {
      map['time_zone'] = Variable<String>(timeZone.value);
    }
    if (enabled.present) {
      map['enabled'] = Variable<bool>(enabled.value);
    }
    if (version.present) {
      map['version'] = Variable<int>(version.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('QuietHoursRulesCompanion(')
          ..write('id: $id, ')
          ..write('weekdays: $weekdays, ')
          ..write('startLocal: $startLocal, ')
          ..write('endLocal: $endLocal, ')
          ..write('timeZone: $timeZone, ')
          ..write('enabled: $enabled, ')
          ..write('version: $version, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $InstanceTableTable extends InstanceTable
    with TableInfo<$InstanceTableTable, InstanceRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $InstanceTableTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _instanceIdMeta = const VerificationMeta(
    'instanceId',
  );
  @override
  late final GeneratedColumn<String> instanceId = GeneratedColumn<String>(
    'instance_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _productNameMeta = const VerificationMeta(
    'productName',
  );
  @override
  late final GeneratedColumn<String> productName = GeneratedColumn<String>(
    'product_name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _accentColorMeta = const VerificationMeta(
    'accentColor',
  );
  @override
  late final GeneratedColumn<String> accentColor = GeneratedColumn<String>(
    'accent_color',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _logoFileIdMeta = const VerificationMeta(
    'logoFileId',
  );
  @override
  late final GeneratedColumn<String> logoFileId = GeneratedColumn<String>(
    'logo_file_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _brandingVersionMeta = const VerificationMeta(
    'brandingVersion',
  );
  @override
  late final GeneratedColumn<int> brandingVersion = GeneratedColumn<int>(
    'branding_version',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _localeDefaultMeta = const VerificationMeta(
    'localeDefault',
  );
  @override
  late final GeneratedColumn<String> localeDefault = GeneratedColumn<String>(
    'locale_default',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _specVersionMeta = const VerificationMeta(
    'specVersion',
  );
  @override
  late final GeneratedColumn<String> specVersion = GeneratedColumn<String>(
    'spec_version',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _featuresMeta = const VerificationMeta(
    'features',
  );
  @override
  late final GeneratedColumn<String> features = GeneratedColumn<String>(
    'features',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _limitsMeta = const VerificationMeta('limits');
  @override
  late final GeneratedColumn<String> limits = GeneratedColumn<String>(
    'limits',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _appLockMeta = const VerificationMeta(
    'appLock',
  );
  @override
  late final GeneratedColumn<String> appLock = GeneratedColumn<String>(
    'app_lock',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    instanceId,
    productName,
    accentColor,
    logoFileId,
    brandingVersion,
    localeDefault,
    specVersion,
    features,
    limits,
    appLock,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'instance';
  @override
  VerificationContext validateIntegrity(
    Insertable<InstanceRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('instance_id')) {
      context.handle(
        _instanceIdMeta,
        instanceId.isAcceptableOrUnknown(data['instance_id']!, _instanceIdMeta),
      );
    } else if (isInserting) {
      context.missing(_instanceIdMeta);
    }
    if (data.containsKey('product_name')) {
      context.handle(
        _productNameMeta,
        productName.isAcceptableOrUnknown(
          data['product_name']!,
          _productNameMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_productNameMeta);
    }
    if (data.containsKey('accent_color')) {
      context.handle(
        _accentColorMeta,
        accentColor.isAcceptableOrUnknown(
          data['accent_color']!,
          _accentColorMeta,
        ),
      );
    }
    if (data.containsKey('logo_file_id')) {
      context.handle(
        _logoFileIdMeta,
        logoFileId.isAcceptableOrUnknown(
          data['logo_file_id']!,
          _logoFileIdMeta,
        ),
      );
    }
    if (data.containsKey('branding_version')) {
      context.handle(
        _brandingVersionMeta,
        brandingVersion.isAcceptableOrUnknown(
          data['branding_version']!,
          _brandingVersionMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_brandingVersionMeta);
    }
    if (data.containsKey('locale_default')) {
      context.handle(
        _localeDefaultMeta,
        localeDefault.isAcceptableOrUnknown(
          data['locale_default']!,
          _localeDefaultMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_localeDefaultMeta);
    }
    if (data.containsKey('spec_version')) {
      context.handle(
        _specVersionMeta,
        specVersion.isAcceptableOrUnknown(
          data['spec_version']!,
          _specVersionMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_specVersionMeta);
    }
    if (data.containsKey('features')) {
      context.handle(
        _featuresMeta,
        features.isAcceptableOrUnknown(data['features']!, _featuresMeta),
      );
    } else if (isInserting) {
      context.missing(_featuresMeta);
    }
    if (data.containsKey('limits')) {
      context.handle(
        _limitsMeta,
        limits.isAcceptableOrUnknown(data['limits']!, _limitsMeta),
      );
    } else if (isInserting) {
      context.missing(_limitsMeta);
    }
    if (data.containsKey('app_lock')) {
      context.handle(
        _appLockMeta,
        appLock.isAcceptableOrUnknown(data['app_lock']!, _appLockMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {instanceId};
  @override
  InstanceRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return InstanceRow(
      instanceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}instance_id'],
      )!,
      productName: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}product_name'],
      )!,
      accentColor: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}accent_color'],
      ),
      logoFileId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}logo_file_id'],
      ),
      brandingVersion: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}branding_version'],
      )!,
      localeDefault: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}locale_default'],
      )!,
      specVersion: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}spec_version'],
      )!,
      features: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}features'],
      )!,
      limits: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}limits'],
      )!,
      appLock: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}app_lock'],
      ),
    );
  }

  @override
  $InstanceTableTable createAlias(String alias) {
    return $InstanceTableTable(attachedDatabase, alias);
  }
}

class InstanceRow extends DataClass implements Insertable<InstanceRow> {
  /// API `InstanceInfo.instance_id`.
  final String instanceId;

  /// 03 `instance_settings` key `branding.product_name`.
  final String productName;

  /// 03 `instance_settings` key `branding.accent_color`.
  final String? accentColor;

  /// 03 `instance_settings` key `branding.logo_file_id`.
  final String? logoFileId;

  /// API `Branding.version` (03 `instance_settings.version`).
  final int brandingVersion;

  /// 03 `instance_settings` key `locale.default`.
  final String localeDefault;

  /// API `InstanceInfo.spec_version`.
  final String specVersion;

  /// API `InstanceInfo.features` (evaluated switches) as a JSON object.
  final String features;

  /// API `InstanceLimits` as a JSON object.
  final String limits;

  /// API `InstanceInfo.app_lock` (`AppLockPolicy`) as a JSON object; null in a row stored
  /// before schema version 5 until the next `getInstance` (brief M5-08 Design note 1).
  final String? appLock;
  const InstanceRow({
    required this.instanceId,
    required this.productName,
    this.accentColor,
    this.logoFileId,
    required this.brandingVersion,
    required this.localeDefault,
    required this.specVersion,
    required this.features,
    required this.limits,
    this.appLock,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['instance_id'] = Variable<String>(instanceId);
    map['product_name'] = Variable<String>(productName);
    if (!nullToAbsent || accentColor != null) {
      map['accent_color'] = Variable<String>(accentColor);
    }
    if (!nullToAbsent || logoFileId != null) {
      map['logo_file_id'] = Variable<String>(logoFileId);
    }
    map['branding_version'] = Variable<int>(brandingVersion);
    map['locale_default'] = Variable<String>(localeDefault);
    map['spec_version'] = Variable<String>(specVersion);
    map['features'] = Variable<String>(features);
    map['limits'] = Variable<String>(limits);
    if (!nullToAbsent || appLock != null) {
      map['app_lock'] = Variable<String>(appLock);
    }
    return map;
  }

  InstanceTableCompanion toCompanion(bool nullToAbsent) {
    return InstanceTableCompanion(
      instanceId: Value(instanceId),
      productName: Value(productName),
      accentColor: accentColor == null && nullToAbsent
          ? const Value.absent()
          : Value(accentColor),
      logoFileId: logoFileId == null && nullToAbsent
          ? const Value.absent()
          : Value(logoFileId),
      brandingVersion: Value(brandingVersion),
      localeDefault: Value(localeDefault),
      specVersion: Value(specVersion),
      features: Value(features),
      limits: Value(limits),
      appLock: appLock == null && nullToAbsent
          ? const Value.absent()
          : Value(appLock),
    );
  }

  factory InstanceRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return InstanceRow(
      instanceId: serializer.fromJson<String>(json['instanceId']),
      productName: serializer.fromJson<String>(json['productName']),
      accentColor: serializer.fromJson<String?>(json['accentColor']),
      logoFileId: serializer.fromJson<String?>(json['logoFileId']),
      brandingVersion: serializer.fromJson<int>(json['brandingVersion']),
      localeDefault: serializer.fromJson<String>(json['localeDefault']),
      specVersion: serializer.fromJson<String>(json['specVersion']),
      features: serializer.fromJson<String>(json['features']),
      limits: serializer.fromJson<String>(json['limits']),
      appLock: serializer.fromJson<String?>(json['appLock']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'instanceId': serializer.toJson<String>(instanceId),
      'productName': serializer.toJson<String>(productName),
      'accentColor': serializer.toJson<String?>(accentColor),
      'logoFileId': serializer.toJson<String?>(logoFileId),
      'brandingVersion': serializer.toJson<int>(brandingVersion),
      'localeDefault': serializer.toJson<String>(localeDefault),
      'specVersion': serializer.toJson<String>(specVersion),
      'features': serializer.toJson<String>(features),
      'limits': serializer.toJson<String>(limits),
      'appLock': serializer.toJson<String?>(appLock),
    };
  }

  InstanceRow copyWith({
    String? instanceId,
    String? productName,
    Value<String?> accentColor = const Value.absent(),
    Value<String?> logoFileId = const Value.absent(),
    int? brandingVersion,
    String? localeDefault,
    String? specVersion,
    String? features,
    String? limits,
    Value<String?> appLock = const Value.absent(),
  }) => InstanceRow(
    instanceId: instanceId ?? this.instanceId,
    productName: productName ?? this.productName,
    accentColor: accentColor.present ? accentColor.value : this.accentColor,
    logoFileId: logoFileId.present ? logoFileId.value : this.logoFileId,
    brandingVersion: brandingVersion ?? this.brandingVersion,
    localeDefault: localeDefault ?? this.localeDefault,
    specVersion: specVersion ?? this.specVersion,
    features: features ?? this.features,
    limits: limits ?? this.limits,
    appLock: appLock.present ? appLock.value : this.appLock,
  );
  InstanceRow copyWithCompanion(InstanceTableCompanion data) {
    return InstanceRow(
      instanceId: data.instanceId.present
          ? data.instanceId.value
          : this.instanceId,
      productName: data.productName.present
          ? data.productName.value
          : this.productName,
      accentColor: data.accentColor.present
          ? data.accentColor.value
          : this.accentColor,
      logoFileId: data.logoFileId.present
          ? data.logoFileId.value
          : this.logoFileId,
      brandingVersion: data.brandingVersion.present
          ? data.brandingVersion.value
          : this.brandingVersion,
      localeDefault: data.localeDefault.present
          ? data.localeDefault.value
          : this.localeDefault,
      specVersion: data.specVersion.present
          ? data.specVersion.value
          : this.specVersion,
      features: data.features.present ? data.features.value : this.features,
      limits: data.limits.present ? data.limits.value : this.limits,
      appLock: data.appLock.present ? data.appLock.value : this.appLock,
    );
  }

  @override
  String toString() {
    return (StringBuffer('InstanceRow(')
          ..write('instanceId: $instanceId, ')
          ..write('productName: $productName, ')
          ..write('accentColor: $accentColor, ')
          ..write('logoFileId: $logoFileId, ')
          ..write('brandingVersion: $brandingVersion, ')
          ..write('localeDefault: $localeDefault, ')
          ..write('specVersion: $specVersion, ')
          ..write('features: $features, ')
          ..write('limits: $limits, ')
          ..write('appLock: $appLock')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    instanceId,
    productName,
    accentColor,
    logoFileId,
    brandingVersion,
    localeDefault,
    specVersion,
    features,
    limits,
    appLock,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is InstanceRow &&
          other.instanceId == this.instanceId &&
          other.productName == this.productName &&
          other.accentColor == this.accentColor &&
          other.logoFileId == this.logoFileId &&
          other.brandingVersion == this.brandingVersion &&
          other.localeDefault == this.localeDefault &&
          other.specVersion == this.specVersion &&
          other.features == this.features &&
          other.limits == this.limits &&
          other.appLock == this.appLock);
}

class InstanceTableCompanion extends UpdateCompanion<InstanceRow> {
  final Value<String> instanceId;
  final Value<String> productName;
  final Value<String?> accentColor;
  final Value<String?> logoFileId;
  final Value<int> brandingVersion;
  final Value<String> localeDefault;
  final Value<String> specVersion;
  final Value<String> features;
  final Value<String> limits;
  final Value<String?> appLock;
  final Value<int> rowid;
  const InstanceTableCompanion({
    this.instanceId = const Value.absent(),
    this.productName = const Value.absent(),
    this.accentColor = const Value.absent(),
    this.logoFileId = const Value.absent(),
    this.brandingVersion = const Value.absent(),
    this.localeDefault = const Value.absent(),
    this.specVersion = const Value.absent(),
    this.features = const Value.absent(),
    this.limits = const Value.absent(),
    this.appLock = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  InstanceTableCompanion.insert({
    required String instanceId,
    required String productName,
    this.accentColor = const Value.absent(),
    this.logoFileId = const Value.absent(),
    required int brandingVersion,
    required String localeDefault,
    required String specVersion,
    required String features,
    required String limits,
    this.appLock = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : instanceId = Value(instanceId),
       productName = Value(productName),
       brandingVersion = Value(brandingVersion),
       localeDefault = Value(localeDefault),
       specVersion = Value(specVersion),
       features = Value(features),
       limits = Value(limits);
  static Insertable<InstanceRow> custom({
    Expression<String>? instanceId,
    Expression<String>? productName,
    Expression<String>? accentColor,
    Expression<String>? logoFileId,
    Expression<int>? brandingVersion,
    Expression<String>? localeDefault,
    Expression<String>? specVersion,
    Expression<String>? features,
    Expression<String>? limits,
    Expression<String>? appLock,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (instanceId != null) 'instance_id': instanceId,
      if (productName != null) 'product_name': productName,
      if (accentColor != null) 'accent_color': accentColor,
      if (logoFileId != null) 'logo_file_id': logoFileId,
      if (brandingVersion != null) 'branding_version': brandingVersion,
      if (localeDefault != null) 'locale_default': localeDefault,
      if (specVersion != null) 'spec_version': specVersion,
      if (features != null) 'features': features,
      if (limits != null) 'limits': limits,
      if (appLock != null) 'app_lock': appLock,
      if (rowid != null) 'rowid': rowid,
    });
  }

  InstanceTableCompanion copyWith({
    Value<String>? instanceId,
    Value<String>? productName,
    Value<String?>? accentColor,
    Value<String?>? logoFileId,
    Value<int>? brandingVersion,
    Value<String>? localeDefault,
    Value<String>? specVersion,
    Value<String>? features,
    Value<String>? limits,
    Value<String?>? appLock,
    Value<int>? rowid,
  }) {
    return InstanceTableCompanion(
      instanceId: instanceId ?? this.instanceId,
      productName: productName ?? this.productName,
      accentColor: accentColor ?? this.accentColor,
      logoFileId: logoFileId ?? this.logoFileId,
      brandingVersion: brandingVersion ?? this.brandingVersion,
      localeDefault: localeDefault ?? this.localeDefault,
      specVersion: specVersion ?? this.specVersion,
      features: features ?? this.features,
      limits: limits ?? this.limits,
      appLock: appLock ?? this.appLock,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (instanceId.present) {
      map['instance_id'] = Variable<String>(instanceId.value);
    }
    if (productName.present) {
      map['product_name'] = Variable<String>(productName.value);
    }
    if (accentColor.present) {
      map['accent_color'] = Variable<String>(accentColor.value);
    }
    if (logoFileId.present) {
      map['logo_file_id'] = Variable<String>(logoFileId.value);
    }
    if (brandingVersion.present) {
      map['branding_version'] = Variable<int>(brandingVersion.value);
    }
    if (localeDefault.present) {
      map['locale_default'] = Variable<String>(localeDefault.value);
    }
    if (specVersion.present) {
      map['spec_version'] = Variable<String>(specVersion.value);
    }
    if (features.present) {
      map['features'] = Variable<String>(features.value);
    }
    if (limits.present) {
      map['limits'] = Variable<String>(limits.value);
    }
    if (appLock.present) {
      map['app_lock'] = Variable<String>(appLock.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('InstanceTableCompanion(')
          ..write('instanceId: $instanceId, ')
          ..write('productName: $productName, ')
          ..write('accentColor: $accentColor, ')
          ..write('logoFileId: $logoFileId, ')
          ..write('brandingVersion: $brandingVersion, ')
          ..write('localeDefault: $localeDefault, ')
          ..write('specVersion: $specVersion, ')
          ..write('features: $features, ')
          ..write('limits: $limits, ')
          ..write('appLock: $appLock, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $OutboxTable extends Outbox with TableInfo<$OutboxTable, OutboxRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $OutboxTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _dependsOnMeta = const VerificationMeta(
    'dependsOn',
  );
  @override
  late final GeneratedColumn<String> dependsOn = GeneratedColumn<String>(
    'depends_on',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _payloadMeta = const VerificationMeta(
    'payload',
  );
  @override
  late final GeneratedColumn<String> payload = GeneratedColumn<String>(
    'payload',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _expectedVersionMeta = const VerificationMeta(
    'expectedVersion',
  );
  @override
  late final GeneratedColumn<int> expectedVersion = GeneratedColumn<int>(
    'expected_version',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _stateMeta = const VerificationMeta('state');
  @override
  late final GeneratedColumn<String> state = GeneratedColumn<String>(
    'state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _attemptsMeta = const VerificationMeta(
    'attempts',
  );
  @override
  late final GeneratedColumn<int> attempts = GeneratedColumn<int>(
    'attempts',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultValue: const Constant(0),
  );
  static const VerificationMeta _nextAttemptAtMeta = const VerificationMeta(
    'nextAttemptAt',
  );
  @override
  late final GeneratedColumn<int> nextAttemptAt = GeneratedColumn<int>(
    'next_attempt_at',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _lastErrorCodeMeta = const VerificationMeta(
    'lastErrorCode',
  );
  @override
  late final GeneratedColumn<String> lastErrorCode = GeneratedColumn<String>(
    'last_error_code',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _lastErrorReasonMeta = const VerificationMeta(
    'lastErrorReason',
  );
  @override
  late final GeneratedColumn<String> lastErrorReason = GeneratedColumn<String>(
    'last_error_reason',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _conflictCurrentMeta = const VerificationMeta(
    'conflictCurrent',
  );
  @override
  late final GeneratedColumn<String> conflictCurrent = GeneratedColumn<String>(
    'conflict_current',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<int> createdAt = GeneratedColumn<int>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _stateChangedAtMeta = const VerificationMeta(
    'stateChangedAt',
  );
  @override
  late final GeneratedColumn<int> stateChangedAt = GeneratedColumn<int>(
    'state_changed_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    kind,
    threadId,
    dependsOn,
    payload,
    expectedVersion,
    state,
    attempts,
    nextAttemptAt,
    lastErrorCode,
    lastErrorReason,
    conflictCurrent,
    createdAt,
    stateChangedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'outbox';
  @override
  VerificationContext validateIntegrity(
    Insertable<OutboxRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    }
    if (data.containsKey('depends_on')) {
      context.handle(
        _dependsOnMeta,
        dependsOn.isAcceptableOrUnknown(data['depends_on']!, _dependsOnMeta),
      );
    }
    if (data.containsKey('payload')) {
      context.handle(
        _payloadMeta,
        payload.isAcceptableOrUnknown(data['payload']!, _payloadMeta),
      );
    } else if (isInserting) {
      context.missing(_payloadMeta);
    }
    if (data.containsKey('expected_version')) {
      context.handle(
        _expectedVersionMeta,
        expectedVersion.isAcceptableOrUnknown(
          data['expected_version']!,
          _expectedVersionMeta,
        ),
      );
    }
    if (data.containsKey('state')) {
      context.handle(
        _stateMeta,
        state.isAcceptableOrUnknown(data['state']!, _stateMeta),
      );
    } else if (isInserting) {
      context.missing(_stateMeta);
    }
    if (data.containsKey('attempts')) {
      context.handle(
        _attemptsMeta,
        attempts.isAcceptableOrUnknown(data['attempts']!, _attemptsMeta),
      );
    }
    if (data.containsKey('next_attempt_at')) {
      context.handle(
        _nextAttemptAtMeta,
        nextAttemptAt.isAcceptableOrUnknown(
          data['next_attempt_at']!,
          _nextAttemptAtMeta,
        ),
      );
    }
    if (data.containsKey('last_error_code')) {
      context.handle(
        _lastErrorCodeMeta,
        lastErrorCode.isAcceptableOrUnknown(
          data['last_error_code']!,
          _lastErrorCodeMeta,
        ),
      );
    }
    if (data.containsKey('last_error_reason')) {
      context.handle(
        _lastErrorReasonMeta,
        lastErrorReason.isAcceptableOrUnknown(
          data['last_error_reason']!,
          _lastErrorReasonMeta,
        ),
      );
    }
    if (data.containsKey('conflict_current')) {
      context.handle(
        _conflictCurrentMeta,
        conflictCurrent.isAcceptableOrUnknown(
          data['conflict_current']!,
          _conflictCurrentMeta,
        ),
      );
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('state_changed_at')) {
      context.handle(
        _stateChangedAtMeta,
        stateChangedAt.isAcceptableOrUnknown(
          data['state_changed_at']!,
          _stateChangedAtMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_stateChangedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  OutboxRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return OutboxRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      ),
      dependsOn: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}depends_on'],
      ),
      payload: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}payload'],
      )!,
      expectedVersion: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}expected_version'],
      ),
      state: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}state'],
      )!,
      attempts: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}attempts'],
      )!,
      nextAttemptAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}next_attempt_at'],
      ),
      lastErrorCode: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}last_error_code'],
      ),
      lastErrorReason: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}last_error_reason'],
      ),
      conflictCurrent: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}conflict_current'],
      ),
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}created_at'],
      )!,
      stateChangedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}state_changed_at'],
      )!,
    );
  }

  @override
  $OutboxTable createAlias(String alias) {
    return $OutboxTable(attachedDatabase, alias);
  }
}

class OutboxRow extends DataClass implements Insertable<OutboxRow> {
  /// UUIDv7: the `client_msg_id`, `client_interaction_id` or `Idempotency-Key` (04 5).
  final String id;

  /// Name of the operation, for example `postMessage`.
  final String kind;

  /// Thread of the write; null for a write outside a thread.
  final String? threadId;

  /// Outbox entry that must be confirmed first (an upload before its message, 15 7.5).
  final String? dependsOn;

  /// Request body as JSON text.
  final String payload;

  /// `If-Match` version of an edit, if any.
  final int? expectedVersion;

  /// `pending`, `sending`, `waiting`, `failed` or `confirmed` (15 7.5).
  final String state;

  /// Send attempts so far.
  final int attempts;

  /// Earliest next attempt after a backoff.
  final int? nextAttemptAt;

  /// Problem code of the last failure.
  final String? lastErrorCode;

  /// Reason of the last failure.
  final String? lastErrorReason;

  /// JSON of the `current` revision of a `412` (04 13.3).
  final String? conflictCurrent;

  /// Creation time; FIFO order with `id` (15 7.5).
  final int createdAt;

  /// Time of the last state change.
  final int stateChangedAt;
  const OutboxRow({
    required this.id,
    required this.kind,
    this.threadId,
    this.dependsOn,
    required this.payload,
    this.expectedVersion,
    required this.state,
    required this.attempts,
    this.nextAttemptAt,
    this.lastErrorCode,
    this.lastErrorReason,
    this.conflictCurrent,
    required this.createdAt,
    required this.stateChangedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['kind'] = Variable<String>(kind);
    if (!nullToAbsent || threadId != null) {
      map['thread_id'] = Variable<String>(threadId);
    }
    if (!nullToAbsent || dependsOn != null) {
      map['depends_on'] = Variable<String>(dependsOn);
    }
    map['payload'] = Variable<String>(payload);
    if (!nullToAbsent || expectedVersion != null) {
      map['expected_version'] = Variable<int>(expectedVersion);
    }
    map['state'] = Variable<String>(state);
    map['attempts'] = Variable<int>(attempts);
    if (!nullToAbsent || nextAttemptAt != null) {
      map['next_attempt_at'] = Variable<int>(nextAttemptAt);
    }
    if (!nullToAbsent || lastErrorCode != null) {
      map['last_error_code'] = Variable<String>(lastErrorCode);
    }
    if (!nullToAbsent || lastErrorReason != null) {
      map['last_error_reason'] = Variable<String>(lastErrorReason);
    }
    if (!nullToAbsent || conflictCurrent != null) {
      map['conflict_current'] = Variable<String>(conflictCurrent);
    }
    map['created_at'] = Variable<int>(createdAt);
    map['state_changed_at'] = Variable<int>(stateChangedAt);
    return map;
  }

  OutboxCompanion toCompanion(bool nullToAbsent) {
    return OutboxCompanion(
      id: Value(id),
      kind: Value(kind),
      threadId: threadId == null && nullToAbsent
          ? const Value.absent()
          : Value(threadId),
      dependsOn: dependsOn == null && nullToAbsent
          ? const Value.absent()
          : Value(dependsOn),
      payload: Value(payload),
      expectedVersion: expectedVersion == null && nullToAbsent
          ? const Value.absent()
          : Value(expectedVersion),
      state: Value(state),
      attempts: Value(attempts),
      nextAttemptAt: nextAttemptAt == null && nullToAbsent
          ? const Value.absent()
          : Value(nextAttemptAt),
      lastErrorCode: lastErrorCode == null && nullToAbsent
          ? const Value.absent()
          : Value(lastErrorCode),
      lastErrorReason: lastErrorReason == null && nullToAbsent
          ? const Value.absent()
          : Value(lastErrorReason),
      conflictCurrent: conflictCurrent == null && nullToAbsent
          ? const Value.absent()
          : Value(conflictCurrent),
      createdAt: Value(createdAt),
      stateChangedAt: Value(stateChangedAt),
    );
  }

  factory OutboxRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return OutboxRow(
      id: serializer.fromJson<String>(json['id']),
      kind: serializer.fromJson<String>(json['kind']),
      threadId: serializer.fromJson<String?>(json['threadId']),
      dependsOn: serializer.fromJson<String?>(json['dependsOn']),
      payload: serializer.fromJson<String>(json['payload']),
      expectedVersion: serializer.fromJson<int?>(json['expectedVersion']),
      state: serializer.fromJson<String>(json['state']),
      attempts: serializer.fromJson<int>(json['attempts']),
      nextAttemptAt: serializer.fromJson<int?>(json['nextAttemptAt']),
      lastErrorCode: serializer.fromJson<String?>(json['lastErrorCode']),
      lastErrorReason: serializer.fromJson<String?>(json['lastErrorReason']),
      conflictCurrent: serializer.fromJson<String?>(json['conflictCurrent']),
      createdAt: serializer.fromJson<int>(json['createdAt']),
      stateChangedAt: serializer.fromJson<int>(json['stateChangedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'kind': serializer.toJson<String>(kind),
      'threadId': serializer.toJson<String?>(threadId),
      'dependsOn': serializer.toJson<String?>(dependsOn),
      'payload': serializer.toJson<String>(payload),
      'expectedVersion': serializer.toJson<int?>(expectedVersion),
      'state': serializer.toJson<String>(state),
      'attempts': serializer.toJson<int>(attempts),
      'nextAttemptAt': serializer.toJson<int?>(nextAttemptAt),
      'lastErrorCode': serializer.toJson<String?>(lastErrorCode),
      'lastErrorReason': serializer.toJson<String?>(lastErrorReason),
      'conflictCurrent': serializer.toJson<String?>(conflictCurrent),
      'createdAt': serializer.toJson<int>(createdAt),
      'stateChangedAt': serializer.toJson<int>(stateChangedAt),
    };
  }

  OutboxRow copyWith({
    String? id,
    String? kind,
    Value<String?> threadId = const Value.absent(),
    Value<String?> dependsOn = const Value.absent(),
    String? payload,
    Value<int?> expectedVersion = const Value.absent(),
    String? state,
    int? attempts,
    Value<int?> nextAttemptAt = const Value.absent(),
    Value<String?> lastErrorCode = const Value.absent(),
    Value<String?> lastErrorReason = const Value.absent(),
    Value<String?> conflictCurrent = const Value.absent(),
    int? createdAt,
    int? stateChangedAt,
  }) => OutboxRow(
    id: id ?? this.id,
    kind: kind ?? this.kind,
    threadId: threadId.present ? threadId.value : this.threadId,
    dependsOn: dependsOn.present ? dependsOn.value : this.dependsOn,
    payload: payload ?? this.payload,
    expectedVersion: expectedVersion.present
        ? expectedVersion.value
        : this.expectedVersion,
    state: state ?? this.state,
    attempts: attempts ?? this.attempts,
    nextAttemptAt: nextAttemptAt.present
        ? nextAttemptAt.value
        : this.nextAttemptAt,
    lastErrorCode: lastErrorCode.present
        ? lastErrorCode.value
        : this.lastErrorCode,
    lastErrorReason: lastErrorReason.present
        ? lastErrorReason.value
        : this.lastErrorReason,
    conflictCurrent: conflictCurrent.present
        ? conflictCurrent.value
        : this.conflictCurrent,
    createdAt: createdAt ?? this.createdAt,
    stateChangedAt: stateChangedAt ?? this.stateChangedAt,
  );
  OutboxRow copyWithCompanion(OutboxCompanion data) {
    return OutboxRow(
      id: data.id.present ? data.id.value : this.id,
      kind: data.kind.present ? data.kind.value : this.kind,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      dependsOn: data.dependsOn.present ? data.dependsOn.value : this.dependsOn,
      payload: data.payload.present ? data.payload.value : this.payload,
      expectedVersion: data.expectedVersion.present
          ? data.expectedVersion.value
          : this.expectedVersion,
      state: data.state.present ? data.state.value : this.state,
      attempts: data.attempts.present ? data.attempts.value : this.attempts,
      nextAttemptAt: data.nextAttemptAt.present
          ? data.nextAttemptAt.value
          : this.nextAttemptAt,
      lastErrorCode: data.lastErrorCode.present
          ? data.lastErrorCode.value
          : this.lastErrorCode,
      lastErrorReason: data.lastErrorReason.present
          ? data.lastErrorReason.value
          : this.lastErrorReason,
      conflictCurrent: data.conflictCurrent.present
          ? data.conflictCurrent.value
          : this.conflictCurrent,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      stateChangedAt: data.stateChangedAt.present
          ? data.stateChangedAt.value
          : this.stateChangedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('OutboxRow(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('threadId: $threadId, ')
          ..write('dependsOn: $dependsOn, ')
          ..write('payload: $payload, ')
          ..write('expectedVersion: $expectedVersion, ')
          ..write('state: $state, ')
          ..write('attempts: $attempts, ')
          ..write('nextAttemptAt: $nextAttemptAt, ')
          ..write('lastErrorCode: $lastErrorCode, ')
          ..write('lastErrorReason: $lastErrorReason, ')
          ..write('conflictCurrent: $conflictCurrent, ')
          ..write('createdAt: $createdAt, ')
          ..write('stateChangedAt: $stateChangedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    kind,
    threadId,
    dependsOn,
    payload,
    expectedVersion,
    state,
    attempts,
    nextAttemptAt,
    lastErrorCode,
    lastErrorReason,
    conflictCurrent,
    createdAt,
    stateChangedAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is OutboxRow &&
          other.id == this.id &&
          other.kind == this.kind &&
          other.threadId == this.threadId &&
          other.dependsOn == this.dependsOn &&
          other.payload == this.payload &&
          other.expectedVersion == this.expectedVersion &&
          other.state == this.state &&
          other.attempts == this.attempts &&
          other.nextAttemptAt == this.nextAttemptAt &&
          other.lastErrorCode == this.lastErrorCode &&
          other.lastErrorReason == this.lastErrorReason &&
          other.conflictCurrent == this.conflictCurrent &&
          other.createdAt == this.createdAt &&
          other.stateChangedAt == this.stateChangedAt);
}

class OutboxCompanion extends UpdateCompanion<OutboxRow> {
  final Value<String> id;
  final Value<String> kind;
  final Value<String?> threadId;
  final Value<String?> dependsOn;
  final Value<String> payload;
  final Value<int?> expectedVersion;
  final Value<String> state;
  final Value<int> attempts;
  final Value<int?> nextAttemptAt;
  final Value<String?> lastErrorCode;
  final Value<String?> lastErrorReason;
  final Value<String?> conflictCurrent;
  final Value<int> createdAt;
  final Value<int> stateChangedAt;
  final Value<int> rowid;
  const OutboxCompanion({
    this.id = const Value.absent(),
    this.kind = const Value.absent(),
    this.threadId = const Value.absent(),
    this.dependsOn = const Value.absent(),
    this.payload = const Value.absent(),
    this.expectedVersion = const Value.absent(),
    this.state = const Value.absent(),
    this.attempts = const Value.absent(),
    this.nextAttemptAt = const Value.absent(),
    this.lastErrorCode = const Value.absent(),
    this.lastErrorReason = const Value.absent(),
    this.conflictCurrent = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.stateChangedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  OutboxCompanion.insert({
    required String id,
    required String kind,
    this.threadId = const Value.absent(),
    this.dependsOn = const Value.absent(),
    required String payload,
    this.expectedVersion = const Value.absent(),
    required String state,
    this.attempts = const Value.absent(),
    this.nextAttemptAt = const Value.absent(),
    this.lastErrorCode = const Value.absent(),
    this.lastErrorReason = const Value.absent(),
    this.conflictCurrent = const Value.absent(),
    required int createdAt,
    required int stateChangedAt,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       kind = Value(kind),
       payload = Value(payload),
       state = Value(state),
       createdAt = Value(createdAt),
       stateChangedAt = Value(stateChangedAt);
  static Insertable<OutboxRow> custom({
    Expression<String>? id,
    Expression<String>? kind,
    Expression<String>? threadId,
    Expression<String>? dependsOn,
    Expression<String>? payload,
    Expression<int>? expectedVersion,
    Expression<String>? state,
    Expression<int>? attempts,
    Expression<int>? nextAttemptAt,
    Expression<String>? lastErrorCode,
    Expression<String>? lastErrorReason,
    Expression<String>? conflictCurrent,
    Expression<int>? createdAt,
    Expression<int>? stateChangedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (kind != null) 'kind': kind,
      if (threadId != null) 'thread_id': threadId,
      if (dependsOn != null) 'depends_on': dependsOn,
      if (payload != null) 'payload': payload,
      if (expectedVersion != null) 'expected_version': expectedVersion,
      if (state != null) 'state': state,
      if (attempts != null) 'attempts': attempts,
      if (nextAttemptAt != null) 'next_attempt_at': nextAttemptAt,
      if (lastErrorCode != null) 'last_error_code': lastErrorCode,
      if (lastErrorReason != null) 'last_error_reason': lastErrorReason,
      if (conflictCurrent != null) 'conflict_current': conflictCurrent,
      if (createdAt != null) 'created_at': createdAt,
      if (stateChangedAt != null) 'state_changed_at': stateChangedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  OutboxCompanion copyWith({
    Value<String>? id,
    Value<String>? kind,
    Value<String?>? threadId,
    Value<String?>? dependsOn,
    Value<String>? payload,
    Value<int?>? expectedVersion,
    Value<String>? state,
    Value<int>? attempts,
    Value<int?>? nextAttemptAt,
    Value<String?>? lastErrorCode,
    Value<String?>? lastErrorReason,
    Value<String?>? conflictCurrent,
    Value<int>? createdAt,
    Value<int>? stateChangedAt,
    Value<int>? rowid,
  }) {
    return OutboxCompanion(
      id: id ?? this.id,
      kind: kind ?? this.kind,
      threadId: threadId ?? this.threadId,
      dependsOn: dependsOn ?? this.dependsOn,
      payload: payload ?? this.payload,
      expectedVersion: expectedVersion ?? this.expectedVersion,
      state: state ?? this.state,
      attempts: attempts ?? this.attempts,
      nextAttemptAt: nextAttemptAt ?? this.nextAttemptAt,
      lastErrorCode: lastErrorCode ?? this.lastErrorCode,
      lastErrorReason: lastErrorReason ?? this.lastErrorReason,
      conflictCurrent: conflictCurrent ?? this.conflictCurrent,
      createdAt: createdAt ?? this.createdAt,
      stateChangedAt: stateChangedAt ?? this.stateChangedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (dependsOn.present) {
      map['depends_on'] = Variable<String>(dependsOn.value);
    }
    if (payload.present) {
      map['payload'] = Variable<String>(payload.value);
    }
    if (expectedVersion.present) {
      map['expected_version'] = Variable<int>(expectedVersion.value);
    }
    if (state.present) {
      map['state'] = Variable<String>(state.value);
    }
    if (attempts.present) {
      map['attempts'] = Variable<int>(attempts.value);
    }
    if (nextAttemptAt.present) {
      map['next_attempt_at'] = Variable<int>(nextAttemptAt.value);
    }
    if (lastErrorCode.present) {
      map['last_error_code'] = Variable<String>(lastErrorCode.value);
    }
    if (lastErrorReason.present) {
      map['last_error_reason'] = Variable<String>(lastErrorReason.value);
    }
    if (conflictCurrent.present) {
      map['conflict_current'] = Variable<String>(conflictCurrent.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<int>(createdAt.value);
    }
    if (stateChangedAt.present) {
      map['state_changed_at'] = Variable<int>(stateChangedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('OutboxCompanion(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('threadId: $threadId, ')
          ..write('dependsOn: $dependsOn, ')
          ..write('payload: $payload, ')
          ..write('expectedVersion: $expectedVersion, ')
          ..write('state: $state, ')
          ..write('attempts: $attempts, ')
          ..write('nextAttemptAt: $nextAttemptAt, ')
          ..write('lastErrorCode: $lastErrorCode, ')
          ..write('lastErrorReason: $lastErrorReason, ')
          ..write('conflictCurrent: $conflictCurrent, ')
          ..write('createdAt: $createdAt, ')
          ..write('stateChangedAt: $stateChangedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $SyncStateTableTable extends SyncStateTable
    with TableInfo<$SyncStateTableTable, SyncStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $SyncStateTableTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<int> id = GeneratedColumn<int>(
    'id',
    aliasedName,
    false,
    check: () => id.equals(1),
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _cursorMeta = const VerificationMeta('cursor');
  @override
  late final GeneratedColumn<int> cursor = GeneratedColumn<int>(
    'cursor',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _syncEpochMeta = const VerificationMeta(
    'syncEpoch',
  );
  @override
  late final GeneratedColumn<String> syncEpoch = GeneratedColumn<String>(
    'sync_epoch',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _headSeqMeta = const VerificationMeta(
    'headSeq',
  );
  @override
  late final GeneratedColumn<int> headSeq = GeneratedColumn<int>(
    'head_seq',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _permissionVersionMeta = const VerificationMeta(
    'permissionVersion',
  );
  @override
  late final GeneratedColumn<int> permissionVersion = GeneratedColumn<int>(
    'permission_version',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _gatewaySessionIdMeta = const VerificationMeta(
    'gatewaySessionId',
  );
  @override
  late final GeneratedColumn<String> gatewaySessionId = GeneratedColumn<String>(
    'gateway_session_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _disconnectedAtMeta = const VerificationMeta(
    'disconnectedAt',
  );
  @override
  late final GeneratedColumn<int> disconnectedAt = GeneratedColumn<int>(
    'disconnected_at',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _lastSnapshotAtMeta = const VerificationMeta(
    'lastSnapshotAt',
  );
  @override
  late final GeneratedColumn<int> lastSnapshotAt = GeneratedColumn<int>(
    'last_snapshot_at',
    aliasedName,
    true,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    cursor,
    syncEpoch,
    headSeq,
    permissionVersion,
    gatewaySessionId,
    disconnectedAt,
    lastSnapshotAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'sync_state';
  @override
  VerificationContext validateIntegrity(
    Insertable<SyncStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    }
    if (data.containsKey('cursor')) {
      context.handle(
        _cursorMeta,
        cursor.isAcceptableOrUnknown(data['cursor']!, _cursorMeta),
      );
    }
    if (data.containsKey('sync_epoch')) {
      context.handle(
        _syncEpochMeta,
        syncEpoch.isAcceptableOrUnknown(data['sync_epoch']!, _syncEpochMeta),
      );
    }
    if (data.containsKey('head_seq')) {
      context.handle(
        _headSeqMeta,
        headSeq.isAcceptableOrUnknown(data['head_seq']!, _headSeqMeta),
      );
    }
    if (data.containsKey('permission_version')) {
      context.handle(
        _permissionVersionMeta,
        permissionVersion.isAcceptableOrUnknown(
          data['permission_version']!,
          _permissionVersionMeta,
        ),
      );
    }
    if (data.containsKey('gateway_session_id')) {
      context.handle(
        _gatewaySessionIdMeta,
        gatewaySessionId.isAcceptableOrUnknown(
          data['gateway_session_id']!,
          _gatewaySessionIdMeta,
        ),
      );
    }
    if (data.containsKey('disconnected_at')) {
      context.handle(
        _disconnectedAtMeta,
        disconnectedAt.isAcceptableOrUnknown(
          data['disconnected_at']!,
          _disconnectedAtMeta,
        ),
      );
    }
    if (data.containsKey('last_snapshot_at')) {
      context.handle(
        _lastSnapshotAtMeta,
        lastSnapshotAt.isAcceptableOrUnknown(
          data['last_snapshot_at']!,
          _lastSnapshotAtMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  SyncStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SyncStateRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}id'],
      )!,
      cursor: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}cursor'],
      ),
      syncEpoch: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}sync_epoch'],
      ),
      headSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}head_seq'],
      ),
      permissionVersion: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}permission_version'],
      ),
      gatewaySessionId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}gateway_session_id'],
      ),
      disconnectedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}disconnected_at'],
      ),
      lastSnapshotAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}last_snapshot_at'],
      ),
    );
  }

  @override
  $SyncStateTableTable createAlias(String alias) {
    return $SyncStateTableTable(attachedDatabase, alias);
  }
}

class SyncStateRow extends DataClass implements Insertable<SyncStateRow> {
  /// Always 1: the table holds one row.
  final int id;

  /// Global `seq` of the last applied page (04 7.1); null before the first sync.
  final int? cursor;

  /// Sync epoch stored with the cursor (04 7.5).
  final String? syncEpoch;

  /// `head_seq` of the last `ready` (04 6.3).
  final int? headSeq;

  /// `permission_version` of the last `ready`.
  final int? permissionVersion;

  /// Gateway session for `resume` (04 6.5).
  final String? gatewaySessionId;

  /// Time the connection was lost.
  final int? disconnectedAt;

  /// Time of the last snapshot (04 7.3).
  final int? lastSnapshotAt;
  const SyncStateRow({
    required this.id,
    this.cursor,
    this.syncEpoch,
    this.headSeq,
    this.permissionVersion,
    this.gatewaySessionId,
    this.disconnectedAt,
    this.lastSnapshotAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<int>(id);
    if (!nullToAbsent || cursor != null) {
      map['cursor'] = Variable<int>(cursor);
    }
    if (!nullToAbsent || syncEpoch != null) {
      map['sync_epoch'] = Variable<String>(syncEpoch);
    }
    if (!nullToAbsent || headSeq != null) {
      map['head_seq'] = Variable<int>(headSeq);
    }
    if (!nullToAbsent || permissionVersion != null) {
      map['permission_version'] = Variable<int>(permissionVersion);
    }
    if (!nullToAbsent || gatewaySessionId != null) {
      map['gateway_session_id'] = Variable<String>(gatewaySessionId);
    }
    if (!nullToAbsent || disconnectedAt != null) {
      map['disconnected_at'] = Variable<int>(disconnectedAt);
    }
    if (!nullToAbsent || lastSnapshotAt != null) {
      map['last_snapshot_at'] = Variable<int>(lastSnapshotAt);
    }
    return map;
  }

  SyncStateTableCompanion toCompanion(bool nullToAbsent) {
    return SyncStateTableCompanion(
      id: Value(id),
      cursor: cursor == null && nullToAbsent
          ? const Value.absent()
          : Value(cursor),
      syncEpoch: syncEpoch == null && nullToAbsent
          ? const Value.absent()
          : Value(syncEpoch),
      headSeq: headSeq == null && nullToAbsent
          ? const Value.absent()
          : Value(headSeq),
      permissionVersion: permissionVersion == null && nullToAbsent
          ? const Value.absent()
          : Value(permissionVersion),
      gatewaySessionId: gatewaySessionId == null && nullToAbsent
          ? const Value.absent()
          : Value(gatewaySessionId),
      disconnectedAt: disconnectedAt == null && nullToAbsent
          ? const Value.absent()
          : Value(disconnectedAt),
      lastSnapshotAt: lastSnapshotAt == null && nullToAbsent
          ? const Value.absent()
          : Value(lastSnapshotAt),
    );
  }

  factory SyncStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SyncStateRow(
      id: serializer.fromJson<int>(json['id']),
      cursor: serializer.fromJson<int?>(json['cursor']),
      syncEpoch: serializer.fromJson<String?>(json['syncEpoch']),
      headSeq: serializer.fromJson<int?>(json['headSeq']),
      permissionVersion: serializer.fromJson<int?>(json['permissionVersion']),
      gatewaySessionId: serializer.fromJson<String?>(json['gatewaySessionId']),
      disconnectedAt: serializer.fromJson<int?>(json['disconnectedAt']),
      lastSnapshotAt: serializer.fromJson<int?>(json['lastSnapshotAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<int>(id),
      'cursor': serializer.toJson<int?>(cursor),
      'syncEpoch': serializer.toJson<String?>(syncEpoch),
      'headSeq': serializer.toJson<int?>(headSeq),
      'permissionVersion': serializer.toJson<int?>(permissionVersion),
      'gatewaySessionId': serializer.toJson<String?>(gatewaySessionId),
      'disconnectedAt': serializer.toJson<int?>(disconnectedAt),
      'lastSnapshotAt': serializer.toJson<int?>(lastSnapshotAt),
    };
  }

  SyncStateRow copyWith({
    int? id,
    Value<int?> cursor = const Value.absent(),
    Value<String?> syncEpoch = const Value.absent(),
    Value<int?> headSeq = const Value.absent(),
    Value<int?> permissionVersion = const Value.absent(),
    Value<String?> gatewaySessionId = const Value.absent(),
    Value<int?> disconnectedAt = const Value.absent(),
    Value<int?> lastSnapshotAt = const Value.absent(),
  }) => SyncStateRow(
    id: id ?? this.id,
    cursor: cursor.present ? cursor.value : this.cursor,
    syncEpoch: syncEpoch.present ? syncEpoch.value : this.syncEpoch,
    headSeq: headSeq.present ? headSeq.value : this.headSeq,
    permissionVersion: permissionVersion.present
        ? permissionVersion.value
        : this.permissionVersion,
    gatewaySessionId: gatewaySessionId.present
        ? gatewaySessionId.value
        : this.gatewaySessionId,
    disconnectedAt: disconnectedAt.present
        ? disconnectedAt.value
        : this.disconnectedAt,
    lastSnapshotAt: lastSnapshotAt.present
        ? lastSnapshotAt.value
        : this.lastSnapshotAt,
  );
  SyncStateRow copyWithCompanion(SyncStateTableCompanion data) {
    return SyncStateRow(
      id: data.id.present ? data.id.value : this.id,
      cursor: data.cursor.present ? data.cursor.value : this.cursor,
      syncEpoch: data.syncEpoch.present ? data.syncEpoch.value : this.syncEpoch,
      headSeq: data.headSeq.present ? data.headSeq.value : this.headSeq,
      permissionVersion: data.permissionVersion.present
          ? data.permissionVersion.value
          : this.permissionVersion,
      gatewaySessionId: data.gatewaySessionId.present
          ? data.gatewaySessionId.value
          : this.gatewaySessionId,
      disconnectedAt: data.disconnectedAt.present
          ? data.disconnectedAt.value
          : this.disconnectedAt,
      lastSnapshotAt: data.lastSnapshotAt.present
          ? data.lastSnapshotAt.value
          : this.lastSnapshotAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SyncStateRow(')
          ..write('id: $id, ')
          ..write('cursor: $cursor, ')
          ..write('syncEpoch: $syncEpoch, ')
          ..write('headSeq: $headSeq, ')
          ..write('permissionVersion: $permissionVersion, ')
          ..write('gatewaySessionId: $gatewaySessionId, ')
          ..write('disconnectedAt: $disconnectedAt, ')
          ..write('lastSnapshotAt: $lastSnapshotAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    cursor,
    syncEpoch,
    headSeq,
    permissionVersion,
    gatewaySessionId,
    disconnectedAt,
    lastSnapshotAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SyncStateRow &&
          other.id == this.id &&
          other.cursor == this.cursor &&
          other.syncEpoch == this.syncEpoch &&
          other.headSeq == this.headSeq &&
          other.permissionVersion == this.permissionVersion &&
          other.gatewaySessionId == this.gatewaySessionId &&
          other.disconnectedAt == this.disconnectedAt &&
          other.lastSnapshotAt == this.lastSnapshotAt);
}

class SyncStateTableCompanion extends UpdateCompanion<SyncStateRow> {
  final Value<int> id;
  final Value<int?> cursor;
  final Value<String?> syncEpoch;
  final Value<int?> headSeq;
  final Value<int?> permissionVersion;
  final Value<String?> gatewaySessionId;
  final Value<int?> disconnectedAt;
  final Value<int?> lastSnapshotAt;
  const SyncStateTableCompanion({
    this.id = const Value.absent(),
    this.cursor = const Value.absent(),
    this.syncEpoch = const Value.absent(),
    this.headSeq = const Value.absent(),
    this.permissionVersion = const Value.absent(),
    this.gatewaySessionId = const Value.absent(),
    this.disconnectedAt = const Value.absent(),
    this.lastSnapshotAt = const Value.absent(),
  });
  SyncStateTableCompanion.insert({
    this.id = const Value.absent(),
    this.cursor = const Value.absent(),
    this.syncEpoch = const Value.absent(),
    this.headSeq = const Value.absent(),
    this.permissionVersion = const Value.absent(),
    this.gatewaySessionId = const Value.absent(),
    this.disconnectedAt = const Value.absent(),
    this.lastSnapshotAt = const Value.absent(),
  });
  static Insertable<SyncStateRow> custom({
    Expression<int>? id,
    Expression<int>? cursor,
    Expression<String>? syncEpoch,
    Expression<int>? headSeq,
    Expression<int>? permissionVersion,
    Expression<String>? gatewaySessionId,
    Expression<int>? disconnectedAt,
    Expression<int>? lastSnapshotAt,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (cursor != null) 'cursor': cursor,
      if (syncEpoch != null) 'sync_epoch': syncEpoch,
      if (headSeq != null) 'head_seq': headSeq,
      if (permissionVersion != null) 'permission_version': permissionVersion,
      if (gatewaySessionId != null) 'gateway_session_id': gatewaySessionId,
      if (disconnectedAt != null) 'disconnected_at': disconnectedAt,
      if (lastSnapshotAt != null) 'last_snapshot_at': lastSnapshotAt,
    });
  }

  SyncStateTableCompanion copyWith({
    Value<int>? id,
    Value<int?>? cursor,
    Value<String?>? syncEpoch,
    Value<int?>? headSeq,
    Value<int?>? permissionVersion,
    Value<String?>? gatewaySessionId,
    Value<int?>? disconnectedAt,
    Value<int?>? lastSnapshotAt,
  }) {
    return SyncStateTableCompanion(
      id: id ?? this.id,
      cursor: cursor ?? this.cursor,
      syncEpoch: syncEpoch ?? this.syncEpoch,
      headSeq: headSeq ?? this.headSeq,
      permissionVersion: permissionVersion ?? this.permissionVersion,
      gatewaySessionId: gatewaySessionId ?? this.gatewaySessionId,
      disconnectedAt: disconnectedAt ?? this.disconnectedAt,
      lastSnapshotAt: lastSnapshotAt ?? this.lastSnapshotAt,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<int>(id.value);
    }
    if (cursor.present) {
      map['cursor'] = Variable<int>(cursor.value);
    }
    if (syncEpoch.present) {
      map['sync_epoch'] = Variable<String>(syncEpoch.value);
    }
    if (headSeq.present) {
      map['head_seq'] = Variable<int>(headSeq.value);
    }
    if (permissionVersion.present) {
      map['permission_version'] = Variable<int>(permissionVersion.value);
    }
    if (gatewaySessionId.present) {
      map['gateway_session_id'] = Variable<String>(gatewaySessionId.value);
    }
    if (disconnectedAt.present) {
      map['disconnected_at'] = Variable<int>(disconnectedAt.value);
    }
    if (lastSnapshotAt.present) {
      map['last_snapshot_at'] = Variable<int>(lastSnapshotAt.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SyncStateTableCompanion(')
          ..write('id: $id, ')
          ..write('cursor: $cursor, ')
          ..write('syncEpoch: $syncEpoch, ')
          ..write('headSeq: $headSeq, ')
          ..write('permissionVersion: $permissionVersion, ')
          ..write('gatewaySessionId: $gatewaySessionId, ')
          ..write('disconnectedAt: $disconnectedAt, ')
          ..write('lastSnapshotAt: $lastSnapshotAt')
          ..write(')'))
        .toString();
  }
}

class $LoadedRangesTableTable extends LoadedRangesTable
    with TableInfo<$LoadedRangesTableTable, LoadedRangeRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $LoadedRangesTableTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _fromSeqMeta = const VerificationMeta(
    'fromSeq',
  );
  @override
  late final GeneratedColumn<int> fromSeq = GeneratedColumn<int>(
    'from_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _toSeqMeta = const VerificationMeta('toSeq');
  @override
  late final GeneratedColumn<int> toSeq = GeneratedColumn<int>(
    'to_seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [threadId, fromSeq, toSeq];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'loaded_ranges';
  @override
  VerificationContext validateIntegrity(
    Insertable<LoadedRangeRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('from_seq')) {
      context.handle(
        _fromSeqMeta,
        fromSeq.isAcceptableOrUnknown(data['from_seq']!, _fromSeqMeta),
      );
    } else if (isInserting) {
      context.missing(_fromSeqMeta);
    }
    if (data.containsKey('to_seq')) {
      context.handle(
        _toSeqMeta,
        toSeq.isAcceptableOrUnknown(data['to_seq']!, _toSeqMeta),
      );
    } else if (isInserting) {
      context.missing(_toSeqMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {threadId, fromSeq};
  @override
  LoadedRangeRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return LoadedRangeRow(
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      fromSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}from_seq'],
      )!,
      toSeq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}to_seq'],
      )!,
    );
  }

  @override
  $LoadedRangesTableTable createAlias(String alias) {
    return $LoadedRangesTableTable(attachedDatabase, alias);
  }
}

class LoadedRangeRow extends DataClass implements Insertable<LoadedRangeRow> {
  /// Thread.
  final String threadId;

  /// First loaded position.
  final int fromSeq;

  /// Last loaded position.
  final int toSeq;
  const LoadedRangeRow({
    required this.threadId,
    required this.fromSeq,
    required this.toSeq,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['thread_id'] = Variable<String>(threadId);
    map['from_seq'] = Variable<int>(fromSeq);
    map['to_seq'] = Variable<int>(toSeq);
    return map;
  }

  LoadedRangesTableCompanion toCompanion(bool nullToAbsent) {
    return LoadedRangesTableCompanion(
      threadId: Value(threadId),
      fromSeq: Value(fromSeq),
      toSeq: Value(toSeq),
    );
  }

  factory LoadedRangeRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return LoadedRangeRow(
      threadId: serializer.fromJson<String>(json['threadId']),
      fromSeq: serializer.fromJson<int>(json['fromSeq']),
      toSeq: serializer.fromJson<int>(json['toSeq']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'threadId': serializer.toJson<String>(threadId),
      'fromSeq': serializer.toJson<int>(fromSeq),
      'toSeq': serializer.toJson<int>(toSeq),
    };
  }

  LoadedRangeRow copyWith({String? threadId, int? fromSeq, int? toSeq}) =>
      LoadedRangeRow(
        threadId: threadId ?? this.threadId,
        fromSeq: fromSeq ?? this.fromSeq,
        toSeq: toSeq ?? this.toSeq,
      );
  LoadedRangeRow copyWithCompanion(LoadedRangesTableCompanion data) {
    return LoadedRangeRow(
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      fromSeq: data.fromSeq.present ? data.fromSeq.value : this.fromSeq,
      toSeq: data.toSeq.present ? data.toSeq.value : this.toSeq,
    );
  }

  @override
  String toString() {
    return (StringBuffer('LoadedRangeRow(')
          ..write('threadId: $threadId, ')
          ..write('fromSeq: $fromSeq, ')
          ..write('toSeq: $toSeq')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(threadId, fromSeq, toSeq);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is LoadedRangeRow &&
          other.threadId == this.threadId &&
          other.fromSeq == this.fromSeq &&
          other.toSeq == this.toSeq);
}

class LoadedRangesTableCompanion extends UpdateCompanion<LoadedRangeRow> {
  final Value<String> threadId;
  final Value<int> fromSeq;
  final Value<int> toSeq;
  final Value<int> rowid;
  const LoadedRangesTableCompanion({
    this.threadId = const Value.absent(),
    this.fromSeq = const Value.absent(),
    this.toSeq = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  LoadedRangesTableCompanion.insert({
    required String threadId,
    required int fromSeq,
    required int toSeq,
    this.rowid = const Value.absent(),
  }) : threadId = Value(threadId),
       fromSeq = Value(fromSeq),
       toSeq = Value(toSeq);
  static Insertable<LoadedRangeRow> custom({
    Expression<String>? threadId,
    Expression<int>? fromSeq,
    Expression<int>? toSeq,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (threadId != null) 'thread_id': threadId,
      if (fromSeq != null) 'from_seq': fromSeq,
      if (toSeq != null) 'to_seq': toSeq,
      if (rowid != null) 'rowid': rowid,
    });
  }

  LoadedRangesTableCompanion copyWith({
    Value<String>? threadId,
    Value<int>? fromSeq,
    Value<int>? toSeq,
    Value<int>? rowid,
  }) {
    return LoadedRangesTableCompanion(
      threadId: threadId ?? this.threadId,
      fromSeq: fromSeq ?? this.fromSeq,
      toSeq: toSeq ?? this.toSeq,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (fromSeq.present) {
      map['from_seq'] = Variable<int>(fromSeq.value);
    }
    if (toSeq.present) {
      map['to_seq'] = Variable<int>(toSeq.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('LoadedRangesTableCompanion(')
          ..write('threadId: $threadId, ')
          ..write('fromSeq: $fromSeq, ')
          ..write('toSeq: $toSeq, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $FileCacheTable extends FileCache
    with TableInfo<$FileCacheTable, FileCacheRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $FileCacheTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _fileIdMeta = const VerificationMeta('fileId');
  @override
  late final GeneratedColumn<String> fileId = GeneratedColumn<String>(
    'file_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _variantMeta = const VerificationMeta(
    'variant',
  );
  @override
  late final GeneratedColumn<String> variant = GeneratedColumn<String>(
    'variant',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _pathMeta = const VerificationMeta('path');
  @override
  late final GeneratedColumn<String> path = GeneratedColumn<String>(
    'path',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _sizeBytesMeta = const VerificationMeta(
    'sizeBytes',
  );
  @override
  late final GeneratedColumn<int> sizeBytes = GeneratedColumn<int>(
    'size_bytes',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _lastAccessedAtMeta = const VerificationMeta(
    'lastAccessedAt',
  );
  @override
  late final GeneratedColumn<int> lastAccessedAt = GeneratedColumn<int>(
    'last_accessed_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    fileId,
    variant,
    path,
    sizeBytes,
    lastAccessedAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'file_cache';
  @override
  VerificationContext validateIntegrity(
    Insertable<FileCacheRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('file_id')) {
      context.handle(
        _fileIdMeta,
        fileId.isAcceptableOrUnknown(data['file_id']!, _fileIdMeta),
      );
    } else if (isInserting) {
      context.missing(_fileIdMeta);
    }
    if (data.containsKey('variant')) {
      context.handle(
        _variantMeta,
        variant.isAcceptableOrUnknown(data['variant']!, _variantMeta),
      );
    } else if (isInserting) {
      context.missing(_variantMeta);
    }
    if (data.containsKey('path')) {
      context.handle(
        _pathMeta,
        path.isAcceptableOrUnknown(data['path']!, _pathMeta),
      );
    } else if (isInserting) {
      context.missing(_pathMeta);
    }
    if (data.containsKey('size_bytes')) {
      context.handle(
        _sizeBytesMeta,
        sizeBytes.isAcceptableOrUnknown(data['size_bytes']!, _sizeBytesMeta),
      );
    } else if (isInserting) {
      context.missing(_sizeBytesMeta);
    }
    if (data.containsKey('last_accessed_at')) {
      context.handle(
        _lastAccessedAtMeta,
        lastAccessedAt.isAcceptableOrUnknown(
          data['last_accessed_at']!,
          _lastAccessedAtMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_lastAccessedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {fileId, variant};
  @override
  FileCacheRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return FileCacheRow(
      fileId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}file_id'],
      )!,
      variant: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}variant'],
      )!,
      path: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}path'],
      )!,
      sizeBytes: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}size_bytes'],
      )!,
      lastAccessedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}last_accessed_at'],
      )!,
    );
  }

  @override
  $FileCacheTable createAlias(String alias) {
    return $FileCacheTable(attachedDatabase, alias);
  }
}

class FileCacheRow extends DataClass implements Insertable<FileCacheRow> {
  /// The file.
  final String fileId;

  /// `original` or a thumbnail variant.
  final String variant;

  /// Path of the bytes in the file cache.
  final String path;

  /// Size of the bytes on disk.
  final int sizeBytes;

  /// Last access, for the cleanup (15 6.3).
  final int lastAccessedAt;
  const FileCacheRow({
    required this.fileId,
    required this.variant,
    required this.path,
    required this.sizeBytes,
    required this.lastAccessedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['file_id'] = Variable<String>(fileId);
    map['variant'] = Variable<String>(variant);
    map['path'] = Variable<String>(path);
    map['size_bytes'] = Variable<int>(sizeBytes);
    map['last_accessed_at'] = Variable<int>(lastAccessedAt);
    return map;
  }

  FileCacheCompanion toCompanion(bool nullToAbsent) {
    return FileCacheCompanion(
      fileId: Value(fileId),
      variant: Value(variant),
      path: Value(path),
      sizeBytes: Value(sizeBytes),
      lastAccessedAt: Value(lastAccessedAt),
    );
  }

  factory FileCacheRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return FileCacheRow(
      fileId: serializer.fromJson<String>(json['fileId']),
      variant: serializer.fromJson<String>(json['variant']),
      path: serializer.fromJson<String>(json['path']),
      sizeBytes: serializer.fromJson<int>(json['sizeBytes']),
      lastAccessedAt: serializer.fromJson<int>(json['lastAccessedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'fileId': serializer.toJson<String>(fileId),
      'variant': serializer.toJson<String>(variant),
      'path': serializer.toJson<String>(path),
      'sizeBytes': serializer.toJson<int>(sizeBytes),
      'lastAccessedAt': serializer.toJson<int>(lastAccessedAt),
    };
  }

  FileCacheRow copyWith({
    String? fileId,
    String? variant,
    String? path,
    int? sizeBytes,
    int? lastAccessedAt,
  }) => FileCacheRow(
    fileId: fileId ?? this.fileId,
    variant: variant ?? this.variant,
    path: path ?? this.path,
    sizeBytes: sizeBytes ?? this.sizeBytes,
    lastAccessedAt: lastAccessedAt ?? this.lastAccessedAt,
  );
  FileCacheRow copyWithCompanion(FileCacheCompanion data) {
    return FileCacheRow(
      fileId: data.fileId.present ? data.fileId.value : this.fileId,
      variant: data.variant.present ? data.variant.value : this.variant,
      path: data.path.present ? data.path.value : this.path,
      sizeBytes: data.sizeBytes.present ? data.sizeBytes.value : this.sizeBytes,
      lastAccessedAt: data.lastAccessedAt.present
          ? data.lastAccessedAt.value
          : this.lastAccessedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('FileCacheRow(')
          ..write('fileId: $fileId, ')
          ..write('variant: $variant, ')
          ..write('path: $path, ')
          ..write('sizeBytes: $sizeBytes, ')
          ..write('lastAccessedAt: $lastAccessedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(fileId, variant, path, sizeBytes, lastAccessedAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is FileCacheRow &&
          other.fileId == this.fileId &&
          other.variant == this.variant &&
          other.path == this.path &&
          other.sizeBytes == this.sizeBytes &&
          other.lastAccessedAt == this.lastAccessedAt);
}

class FileCacheCompanion extends UpdateCompanion<FileCacheRow> {
  final Value<String> fileId;
  final Value<String> variant;
  final Value<String> path;
  final Value<int> sizeBytes;
  final Value<int> lastAccessedAt;
  final Value<int> rowid;
  const FileCacheCompanion({
    this.fileId = const Value.absent(),
    this.variant = const Value.absent(),
    this.path = const Value.absent(),
    this.sizeBytes = const Value.absent(),
    this.lastAccessedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  FileCacheCompanion.insert({
    required String fileId,
    required String variant,
    required String path,
    required int sizeBytes,
    required int lastAccessedAt,
    this.rowid = const Value.absent(),
  }) : fileId = Value(fileId),
       variant = Value(variant),
       path = Value(path),
       sizeBytes = Value(sizeBytes),
       lastAccessedAt = Value(lastAccessedAt);
  static Insertable<FileCacheRow> custom({
    Expression<String>? fileId,
    Expression<String>? variant,
    Expression<String>? path,
    Expression<int>? sizeBytes,
    Expression<int>? lastAccessedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (fileId != null) 'file_id': fileId,
      if (variant != null) 'variant': variant,
      if (path != null) 'path': path,
      if (sizeBytes != null) 'size_bytes': sizeBytes,
      if (lastAccessedAt != null) 'last_accessed_at': lastAccessedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  FileCacheCompanion copyWith({
    Value<String>? fileId,
    Value<String>? variant,
    Value<String>? path,
    Value<int>? sizeBytes,
    Value<int>? lastAccessedAt,
    Value<int>? rowid,
  }) {
    return FileCacheCompanion(
      fileId: fileId ?? this.fileId,
      variant: variant ?? this.variant,
      path: path ?? this.path,
      sizeBytes: sizeBytes ?? this.sizeBytes,
      lastAccessedAt: lastAccessedAt ?? this.lastAccessedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (fileId.present) {
      map['file_id'] = Variable<String>(fileId.value);
    }
    if (variant.present) {
      map['variant'] = Variable<String>(variant.value);
    }
    if (path.present) {
      map['path'] = Variable<String>(path.value);
    }
    if (sizeBytes.present) {
      map['size_bytes'] = Variable<int>(sizeBytes.value);
    }
    if (lastAccessedAt.present) {
      map['last_accessed_at'] = Variable<int>(lastAccessedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('FileCacheCompanion(')
          ..write('fileId: $fileId, ')
          ..write('variant: $variant, ')
          ..write('path: $path, ')
          ..write('sizeBytes: $sizeBytes, ')
          ..write('lastAccessedAt: $lastAccessedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ShareInboxTable extends ShareInbox
    with TableInfo<$ShareInboxTable, ShareInboxRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ShareInboxTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _targetThreadIdMeta = const VerificationMeta(
    'targetThreadId',
  );
  @override
  late final GeneratedColumn<String> targetThreadId = GeneratedColumn<String>(
    'target_thread_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _payloadMeta = const VerificationMeta(
    'payload',
  );
  @override
  late final GeneratedColumn<String> payload = GeneratedColumn<String>(
    'payload',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _filePathsMeta = const VerificationMeta(
    'filePaths',
  );
  @override
  late final GeneratedColumn<String> filePaths = GeneratedColumn<String>(
    'file_paths',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta(
    'createdAt',
  );
  @override
  late final GeneratedColumn<int> createdAt = GeneratedColumn<int>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    targetThreadId,
    payload,
    filePaths,
    createdAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'share_inbox';
  @override
  VerificationContext validateIntegrity(
    Insertable<ShareInboxRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('target_thread_id')) {
      context.handle(
        _targetThreadIdMeta,
        targetThreadId.isAcceptableOrUnknown(
          data['target_thread_id']!,
          _targetThreadIdMeta,
        ),
      );
    }
    if (data.containsKey('payload')) {
      context.handle(
        _payloadMeta,
        payload.isAcceptableOrUnknown(data['payload']!, _payloadMeta),
      );
    } else if (isInserting) {
      context.missing(_payloadMeta);
    }
    if (data.containsKey('file_paths')) {
      context.handle(
        _filePathsMeta,
        filePaths.isAcceptableOrUnknown(data['file_paths']!, _filePathsMeta),
      );
    } else if (isInserting) {
      context.missing(_filePathsMeta);
    }
    if (data.containsKey('created_at')) {
      context.handle(
        _createdAtMeta,
        createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta),
      );
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ShareInboxRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ShareInboxRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}id'],
      )!,
      targetThreadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_thread_id'],
      ),
      payload: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}payload'],
      )!,
      filePaths: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}file_paths'],
      )!,
      createdAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}created_at'],
      )!,
    );
  }

  @override
  $ShareInboxTable createAlias(String alias) {
    return $ShareInboxTable(attachedDatabase, alias);
  }
}

class ShareInboxRow extends DataClass implements Insertable<ShareInboxRow> {
  /// The `client_msg_id` the extension created.
  final String id;

  /// Thread the person chose, if any.
  final String? targetThreadId;

  /// Shared text and metadata as JSON text.
  final String payload;

  /// Paths of the shared files as a JSON array.
  final String filePaths;

  /// Time the extension created the entry.
  final int createdAt;
  const ShareInboxRow({
    required this.id,
    this.targetThreadId,
    required this.payload,
    required this.filePaths,
    required this.createdAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    if (!nullToAbsent || targetThreadId != null) {
      map['target_thread_id'] = Variable<String>(targetThreadId);
    }
    map['payload'] = Variable<String>(payload);
    map['file_paths'] = Variable<String>(filePaths);
    map['created_at'] = Variable<int>(createdAt);
    return map;
  }

  ShareInboxCompanion toCompanion(bool nullToAbsent) {
    return ShareInboxCompanion(
      id: Value(id),
      targetThreadId: targetThreadId == null && nullToAbsent
          ? const Value.absent()
          : Value(targetThreadId),
      payload: Value(payload),
      filePaths: Value(filePaths),
      createdAt: Value(createdAt),
    );
  }

  factory ShareInboxRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ShareInboxRow(
      id: serializer.fromJson<String>(json['id']),
      targetThreadId: serializer.fromJson<String?>(json['targetThreadId']),
      payload: serializer.fromJson<String>(json['payload']),
      filePaths: serializer.fromJson<String>(json['filePaths']),
      createdAt: serializer.fromJson<int>(json['createdAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'targetThreadId': serializer.toJson<String?>(targetThreadId),
      'payload': serializer.toJson<String>(payload),
      'filePaths': serializer.toJson<String>(filePaths),
      'createdAt': serializer.toJson<int>(createdAt),
    };
  }

  ShareInboxRow copyWith({
    String? id,
    Value<String?> targetThreadId = const Value.absent(),
    String? payload,
    String? filePaths,
    int? createdAt,
  }) => ShareInboxRow(
    id: id ?? this.id,
    targetThreadId: targetThreadId.present
        ? targetThreadId.value
        : this.targetThreadId,
    payload: payload ?? this.payload,
    filePaths: filePaths ?? this.filePaths,
    createdAt: createdAt ?? this.createdAt,
  );
  ShareInboxRow copyWithCompanion(ShareInboxCompanion data) {
    return ShareInboxRow(
      id: data.id.present ? data.id.value : this.id,
      targetThreadId: data.targetThreadId.present
          ? data.targetThreadId.value
          : this.targetThreadId,
      payload: data.payload.present ? data.payload.value : this.payload,
      filePaths: data.filePaths.present ? data.filePaths.value : this.filePaths,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ShareInboxRow(')
          ..write('id: $id, ')
          ..write('targetThreadId: $targetThreadId, ')
          ..write('payload: $payload, ')
          ..write('filePaths: $filePaths, ')
          ..write('createdAt: $createdAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(id, targetThreadId, payload, filePaths, createdAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ShareInboxRow &&
          other.id == this.id &&
          other.targetThreadId == this.targetThreadId &&
          other.payload == this.payload &&
          other.filePaths == this.filePaths &&
          other.createdAt == this.createdAt);
}

class ShareInboxCompanion extends UpdateCompanion<ShareInboxRow> {
  final Value<String> id;
  final Value<String?> targetThreadId;
  final Value<String> payload;
  final Value<String> filePaths;
  final Value<int> createdAt;
  final Value<int> rowid;
  const ShareInboxCompanion({
    this.id = const Value.absent(),
    this.targetThreadId = const Value.absent(),
    this.payload = const Value.absent(),
    this.filePaths = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ShareInboxCompanion.insert({
    required String id,
    this.targetThreadId = const Value.absent(),
    required String payload,
    required String filePaths,
    required int createdAt,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       payload = Value(payload),
       filePaths = Value(filePaths),
       createdAt = Value(createdAt);
  static Insertable<ShareInboxRow> custom({
    Expression<String>? id,
    Expression<String>? targetThreadId,
    Expression<String>? payload,
    Expression<String>? filePaths,
    Expression<int>? createdAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (targetThreadId != null) 'target_thread_id': targetThreadId,
      if (payload != null) 'payload': payload,
      if (filePaths != null) 'file_paths': filePaths,
      if (createdAt != null) 'created_at': createdAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ShareInboxCompanion copyWith({
    Value<String>? id,
    Value<String?>? targetThreadId,
    Value<String>? payload,
    Value<String>? filePaths,
    Value<int>? createdAt,
    Value<int>? rowid,
  }) {
    return ShareInboxCompanion(
      id: id ?? this.id,
      targetThreadId: targetThreadId ?? this.targetThreadId,
      payload: payload ?? this.payload,
      filePaths: filePaths ?? this.filePaths,
      createdAt: createdAt ?? this.createdAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (targetThreadId.present) {
      map['target_thread_id'] = Variable<String>(targetThreadId.value);
    }
    if (payload.present) {
      map['payload'] = Variable<String>(payload.value);
    }
    if (filePaths.present) {
      map['file_paths'] = Variable<String>(filePaths.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<int>(createdAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ShareInboxCompanion(')
          ..write('id: $id, ')
          ..write('targetThreadId: $targetThreadId, ')
          ..write('payload: $payload, ')
          ..write('filePaths: $filePaths, ')
          ..write('createdAt: $createdAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ForumViewStatesTable extends ForumViewStates
    with TableInfo<$ForumViewStatesTable, ForumViewStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ForumViewStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _doneCollapsedMeta = const VerificationMeta(
    'doneCollapsed',
  );
  @override
  late final GeneratedColumn<bool> doneCollapsed = GeneratedColumn<bool>(
    'done_collapsed',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("done_collapsed" IN (0, 1))',
    ),
  );
  @override
  List<GeneratedColumn> get $columns => [channelId, doneCollapsed];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'forum_view_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<ForumViewStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('done_collapsed')) {
      context.handle(
        _doneCollapsedMeta,
        doneCollapsed.isAcceptableOrUnknown(
          data['done_collapsed']!,
          _doneCollapsedMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_doneCollapsedMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {channelId};
  @override
  ForumViewStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ForumViewStateRow(
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      doneCollapsed: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}done_collapsed'],
      )!,
    );
  }

  @override
  $ForumViewStatesTable createAlias(String alias) {
    return $ForumViewStatesTable(attachedDatabase, alias);
  }
}

class ForumViewStateRow extends DataClass
    implements Insertable<ForumViewStateRow> {
  /// The forum channel.
  final String channelId;

  /// Whether the section "Done (n)" is collapsed.
  final bool doneCollapsed;
  const ForumViewStateRow({
    required this.channelId,
    required this.doneCollapsed,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['channel_id'] = Variable<String>(channelId);
    map['done_collapsed'] = Variable<bool>(doneCollapsed);
    return map;
  }

  ForumViewStatesCompanion toCompanion(bool nullToAbsent) {
    return ForumViewStatesCompanion(
      channelId: Value(channelId),
      doneCollapsed: Value(doneCollapsed),
    );
  }

  factory ForumViewStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ForumViewStateRow(
      channelId: serializer.fromJson<String>(json['channelId']),
      doneCollapsed: serializer.fromJson<bool>(json['doneCollapsed']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'channelId': serializer.toJson<String>(channelId),
      'doneCollapsed': serializer.toJson<bool>(doneCollapsed),
    };
  }

  ForumViewStateRow copyWith({String? channelId, bool? doneCollapsed}) =>
      ForumViewStateRow(
        channelId: channelId ?? this.channelId,
        doneCollapsed: doneCollapsed ?? this.doneCollapsed,
      );
  ForumViewStateRow copyWithCompanion(ForumViewStatesCompanion data) {
    return ForumViewStateRow(
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      doneCollapsed: data.doneCollapsed.present
          ? data.doneCollapsed.value
          : this.doneCollapsed,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ForumViewStateRow(')
          ..write('channelId: $channelId, ')
          ..write('doneCollapsed: $doneCollapsed')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(channelId, doneCollapsed);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ForumViewStateRow &&
          other.channelId == this.channelId &&
          other.doneCollapsed == this.doneCollapsed);
}

class ForumViewStatesCompanion extends UpdateCompanion<ForumViewStateRow> {
  final Value<String> channelId;
  final Value<bool> doneCollapsed;
  final Value<int> rowid;
  const ForumViewStatesCompanion({
    this.channelId = const Value.absent(),
    this.doneCollapsed = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ForumViewStatesCompanion.insert({
    required String channelId,
    required bool doneCollapsed,
    this.rowid = const Value.absent(),
  }) : channelId = Value(channelId),
       doneCollapsed = Value(doneCollapsed);
  static Insertable<ForumViewStateRow> custom({
    Expression<String>? channelId,
    Expression<bool>? doneCollapsed,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (channelId != null) 'channel_id': channelId,
      if (doneCollapsed != null) 'done_collapsed': doneCollapsed,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ForumViewStatesCompanion copyWith({
    Value<String>? channelId,
    Value<bool>? doneCollapsed,
    Value<int>? rowid,
  }) {
    return ForumViewStatesCompanion(
      channelId: channelId ?? this.channelId,
      doneCollapsed: doneCollapsed ?? this.doneCollapsed,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (doneCollapsed.present) {
      map['done_collapsed'] = Variable<bool>(doneCollapsed.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ForumViewStatesCompanion(')
          ..write('channelId: $channelId, ')
          ..write('doneCollapsed: $doneCollapsed, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $RecentTargetsTable extends RecentTargets
    with TableInfo<$RecentTargetsTable, RecentTargetRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $RecentTargetsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _targetIdMeta = const VerificationMeta(
    'targetId',
  );
  @override
  late final GeneratedColumn<String> targetId = GeneratedColumn<String>(
    'target_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _visitedAtMeta = const VerificationMeta(
    'visitedAt',
  );
  @override
  late final GeneratedColumn<int> visitedAt = GeneratedColumn<int>(
    'visited_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [kind, targetId, visitedAt];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'recent_targets';
  @override
  VerificationContext validateIntegrity(
    Insertable<RecentTargetRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('target_id')) {
      context.handle(
        _targetIdMeta,
        targetId.isAcceptableOrUnknown(data['target_id']!, _targetIdMeta),
      );
    } else if (isInserting) {
      context.missing(_targetIdMeta);
    }
    if (data.containsKey('visited_at')) {
      context.handle(
        _visitedAtMeta,
        visitedAt.isAcceptableOrUnknown(data['visited_at']!, _visitedAtMeta),
      );
    } else if (isInserting) {
      context.missing(_visitedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {kind, targetId};
  @override
  RecentTargetRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return RecentTargetRow(
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      targetId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_id'],
      )!,
      visitedAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}visited_at'],
      )!,
    );
  }

  @override
  $RecentTargetsTable createAlias(String alias) {
    return $RecentTargetsTable(attachedDatabase, alias);
  }
}

class RecentTargetRow extends DataClass implements Insertable<RecentTargetRow> {
  /// `space`, `channel` or `thread` (`RecentTargetKind.code`).
  final String kind;

  /// Canonical UUID text of the target.
  final String targetId;

  /// Time of the last visit.
  final int visitedAt;
  const RecentTargetRow({
    required this.kind,
    required this.targetId,
    required this.visitedAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['kind'] = Variable<String>(kind);
    map['target_id'] = Variable<String>(targetId);
    map['visited_at'] = Variable<int>(visitedAt);
    return map;
  }

  RecentTargetsCompanion toCompanion(bool nullToAbsent) {
    return RecentTargetsCompanion(
      kind: Value(kind),
      targetId: Value(targetId),
      visitedAt: Value(visitedAt),
    );
  }

  factory RecentTargetRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return RecentTargetRow(
      kind: serializer.fromJson<String>(json['kind']),
      targetId: serializer.fromJson<String>(json['targetId']),
      visitedAt: serializer.fromJson<int>(json['visitedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'kind': serializer.toJson<String>(kind),
      'targetId': serializer.toJson<String>(targetId),
      'visitedAt': serializer.toJson<int>(visitedAt),
    };
  }

  RecentTargetRow copyWith({String? kind, String? targetId, int? visitedAt}) =>
      RecentTargetRow(
        kind: kind ?? this.kind,
        targetId: targetId ?? this.targetId,
        visitedAt: visitedAt ?? this.visitedAt,
      );
  RecentTargetRow copyWithCompanion(RecentTargetsCompanion data) {
    return RecentTargetRow(
      kind: data.kind.present ? data.kind.value : this.kind,
      targetId: data.targetId.present ? data.targetId.value : this.targetId,
      visitedAt: data.visitedAt.present ? data.visitedAt.value : this.visitedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('RecentTargetRow(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('visitedAt: $visitedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(kind, targetId, visitedAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is RecentTargetRow &&
          other.kind == this.kind &&
          other.targetId == this.targetId &&
          other.visitedAt == this.visitedAt);
}

class RecentTargetsCompanion extends UpdateCompanion<RecentTargetRow> {
  final Value<String> kind;
  final Value<String> targetId;
  final Value<int> visitedAt;
  final Value<int> rowid;
  const RecentTargetsCompanion({
    this.kind = const Value.absent(),
    this.targetId = const Value.absent(),
    this.visitedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  RecentTargetsCompanion.insert({
    required String kind,
    required String targetId,
    required int visitedAt,
    this.rowid = const Value.absent(),
  }) : kind = Value(kind),
       targetId = Value(targetId),
       visitedAt = Value(visitedAt);
  static Insertable<RecentTargetRow> custom({
    Expression<String>? kind,
    Expression<String>? targetId,
    Expression<int>? visitedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (kind != null) 'kind': kind,
      if (targetId != null) 'target_id': targetId,
      if (visitedAt != null) 'visited_at': visitedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  RecentTargetsCompanion copyWith({
    Value<String>? kind,
    Value<String>? targetId,
    Value<int>? visitedAt,
    Value<int>? rowid,
  }) {
    return RecentTargetsCompanion(
      kind: kind ?? this.kind,
      targetId: targetId ?? this.targetId,
      visitedAt: visitedAt ?? this.visitedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (targetId.present) {
      map['target_id'] = Variable<String>(targetId.value);
    }
    if (visitedAt.present) {
      map['visited_at'] = Variable<int>(visitedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('RecentTargetsCompanion(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('visitedAt: $visitedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $HostKeyPinsTable extends HostKeyPins
    with TableInfo<$HostKeyPinsTable, HostKeyPinRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $HostKeyPinsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _hostIdMeta = const VerificationMeta('hostId');
  @override
  late final GeneratedColumn<String> hostId = GeneratedColumn<String>(
    'host_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _noisePublicKeyMeta = const VerificationMeta(
    'noisePublicKey',
  );
  @override
  late final GeneratedColumn<String> noisePublicKey = GeneratedColumn<String>(
    'noise_public_key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _keyGenerationMeta = const VerificationMeta(
    'keyGeneration',
  );
  @override
  late final GeneratedColumn<int> keyGeneration = GeneratedColumn<int>(
    'key_generation',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _keyFingerprintMeta = const VerificationMeta(
    'keyFingerprint',
  );
  @override
  late final GeneratedColumn<String> keyFingerprint = GeneratedColumn<String>(
    'key_fingerprint',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _firstSeenAtMeta = const VerificationMeta(
    'firstSeenAt',
  );
  @override
  late final GeneratedColumn<int> firstSeenAt = GeneratedColumn<int>(
    'first_seen_at',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    hostId,
    noisePublicKey,
    keyGeneration,
    keyFingerprint,
    firstSeenAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'host_key_pins';
  @override
  VerificationContext validateIntegrity(
    Insertable<HostKeyPinRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('host_id')) {
      context.handle(
        _hostIdMeta,
        hostId.isAcceptableOrUnknown(data['host_id']!, _hostIdMeta),
      );
    } else if (isInserting) {
      context.missing(_hostIdMeta);
    }
    if (data.containsKey('noise_public_key')) {
      context.handle(
        _noisePublicKeyMeta,
        noisePublicKey.isAcceptableOrUnknown(
          data['noise_public_key']!,
          _noisePublicKeyMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_noisePublicKeyMeta);
    }
    if (data.containsKey('key_generation')) {
      context.handle(
        _keyGenerationMeta,
        keyGeneration.isAcceptableOrUnknown(
          data['key_generation']!,
          _keyGenerationMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_keyGenerationMeta);
    }
    if (data.containsKey('key_fingerprint')) {
      context.handle(
        _keyFingerprintMeta,
        keyFingerprint.isAcceptableOrUnknown(
          data['key_fingerprint']!,
          _keyFingerprintMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_keyFingerprintMeta);
    }
    if (data.containsKey('first_seen_at')) {
      context.handle(
        _firstSeenAtMeta,
        firstSeenAt.isAcceptableOrUnknown(
          data['first_seen_at']!,
          _firstSeenAtMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_firstSeenAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {hostId};
  @override
  HostKeyPinRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return HostKeyPinRow(
      hostId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}host_id'],
      )!,
      noisePublicKey: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}noise_public_key'],
      )!,
      keyGeneration: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}key_generation'],
      )!,
      keyFingerprint: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}key_fingerprint'],
      )!,
      firstSeenAt: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}first_seen_at'],
      )!,
    );
  }

  @override
  $HostKeyPinsTable createAlias(String alias) {
    return $HostKeyPinsTable(attachedDatabase, alias);
  }
}

class HostKeyPinRow extends DataClass implements Insertable<HostKeyPinRow> {
  /// The host, canonical UUID text.
  final String hostId;

  /// The static X25519 key of the host, base64url without padding as in `Host`.
  final String noisePublicKey;

  /// `key_generation` of the host when the pin was written.
  final int keyGeneration;

  /// `key_fingerprint` of the host when the pin was written.
  final String keyFingerprint;

  /// When this device first saw the key (after the first successful handshake).
  final int firstSeenAt;
  const HostKeyPinRow({
    required this.hostId,
    required this.noisePublicKey,
    required this.keyGeneration,
    required this.keyFingerprint,
    required this.firstSeenAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['host_id'] = Variable<String>(hostId);
    map['noise_public_key'] = Variable<String>(noisePublicKey);
    map['key_generation'] = Variable<int>(keyGeneration);
    map['key_fingerprint'] = Variable<String>(keyFingerprint);
    map['first_seen_at'] = Variable<int>(firstSeenAt);
    return map;
  }

  HostKeyPinsCompanion toCompanion(bool nullToAbsent) {
    return HostKeyPinsCompanion(
      hostId: Value(hostId),
      noisePublicKey: Value(noisePublicKey),
      keyGeneration: Value(keyGeneration),
      keyFingerprint: Value(keyFingerprint),
      firstSeenAt: Value(firstSeenAt),
    );
  }

  factory HostKeyPinRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return HostKeyPinRow(
      hostId: serializer.fromJson<String>(json['hostId']),
      noisePublicKey: serializer.fromJson<String>(json['noisePublicKey']),
      keyGeneration: serializer.fromJson<int>(json['keyGeneration']),
      keyFingerprint: serializer.fromJson<String>(json['keyFingerprint']),
      firstSeenAt: serializer.fromJson<int>(json['firstSeenAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'hostId': serializer.toJson<String>(hostId),
      'noisePublicKey': serializer.toJson<String>(noisePublicKey),
      'keyGeneration': serializer.toJson<int>(keyGeneration),
      'keyFingerprint': serializer.toJson<String>(keyFingerprint),
      'firstSeenAt': serializer.toJson<int>(firstSeenAt),
    };
  }

  HostKeyPinRow copyWith({
    String? hostId,
    String? noisePublicKey,
    int? keyGeneration,
    String? keyFingerprint,
    int? firstSeenAt,
  }) => HostKeyPinRow(
    hostId: hostId ?? this.hostId,
    noisePublicKey: noisePublicKey ?? this.noisePublicKey,
    keyGeneration: keyGeneration ?? this.keyGeneration,
    keyFingerprint: keyFingerprint ?? this.keyFingerprint,
    firstSeenAt: firstSeenAt ?? this.firstSeenAt,
  );
  HostKeyPinRow copyWithCompanion(HostKeyPinsCompanion data) {
    return HostKeyPinRow(
      hostId: data.hostId.present ? data.hostId.value : this.hostId,
      noisePublicKey: data.noisePublicKey.present
          ? data.noisePublicKey.value
          : this.noisePublicKey,
      keyGeneration: data.keyGeneration.present
          ? data.keyGeneration.value
          : this.keyGeneration,
      keyFingerprint: data.keyFingerprint.present
          ? data.keyFingerprint.value
          : this.keyFingerprint,
      firstSeenAt: data.firstSeenAt.present
          ? data.firstSeenAt.value
          : this.firstSeenAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('HostKeyPinRow(')
          ..write('hostId: $hostId, ')
          ..write('noisePublicKey: $noisePublicKey, ')
          ..write('keyGeneration: $keyGeneration, ')
          ..write('keyFingerprint: $keyFingerprint, ')
          ..write('firstSeenAt: $firstSeenAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    hostId,
    noisePublicKey,
    keyGeneration,
    keyFingerprint,
    firstSeenAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is HostKeyPinRow &&
          other.hostId == this.hostId &&
          other.noisePublicKey == this.noisePublicKey &&
          other.keyGeneration == this.keyGeneration &&
          other.keyFingerprint == this.keyFingerprint &&
          other.firstSeenAt == this.firstSeenAt);
}

class HostKeyPinsCompanion extends UpdateCompanion<HostKeyPinRow> {
  final Value<String> hostId;
  final Value<String> noisePublicKey;
  final Value<int> keyGeneration;
  final Value<String> keyFingerprint;
  final Value<int> firstSeenAt;
  final Value<int> rowid;
  const HostKeyPinsCompanion({
    this.hostId = const Value.absent(),
    this.noisePublicKey = const Value.absent(),
    this.keyGeneration = const Value.absent(),
    this.keyFingerprint = const Value.absent(),
    this.firstSeenAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  HostKeyPinsCompanion.insert({
    required String hostId,
    required String noisePublicKey,
    required int keyGeneration,
    required String keyFingerprint,
    required int firstSeenAt,
    this.rowid = const Value.absent(),
  }) : hostId = Value(hostId),
       noisePublicKey = Value(noisePublicKey),
       keyGeneration = Value(keyGeneration),
       keyFingerprint = Value(keyFingerprint),
       firstSeenAt = Value(firstSeenAt);
  static Insertable<HostKeyPinRow> custom({
    Expression<String>? hostId,
    Expression<String>? noisePublicKey,
    Expression<int>? keyGeneration,
    Expression<String>? keyFingerprint,
    Expression<int>? firstSeenAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (hostId != null) 'host_id': hostId,
      if (noisePublicKey != null) 'noise_public_key': noisePublicKey,
      if (keyGeneration != null) 'key_generation': keyGeneration,
      if (keyFingerprint != null) 'key_fingerprint': keyFingerprint,
      if (firstSeenAt != null) 'first_seen_at': firstSeenAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  HostKeyPinsCompanion copyWith({
    Value<String>? hostId,
    Value<String>? noisePublicKey,
    Value<int>? keyGeneration,
    Value<String>? keyFingerprint,
    Value<int>? firstSeenAt,
    Value<int>? rowid,
  }) {
    return HostKeyPinsCompanion(
      hostId: hostId ?? this.hostId,
      noisePublicKey: noisePublicKey ?? this.noisePublicKey,
      keyGeneration: keyGeneration ?? this.keyGeneration,
      keyFingerprint: keyFingerprint ?? this.keyFingerprint,
      firstSeenAt: firstSeenAt ?? this.firstSeenAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (hostId.present) {
      map['host_id'] = Variable<String>(hostId.value);
    }
    if (noisePublicKey.present) {
      map['noise_public_key'] = Variable<String>(noisePublicKey.value);
    }
    if (keyGeneration.present) {
      map['key_generation'] = Variable<int>(keyGeneration.value);
    }
    if (keyFingerprint.present) {
      map['key_fingerprint'] = Variable<String>(keyFingerprint.value);
    }
    if (firstSeenAt.present) {
      map['first_seen_at'] = Variable<int>(firstSeenAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('HostKeyPinsCompanion(')
          ..write('hostId: $hostId, ')
          ..write('noisePublicKey: $noisePublicKey, ')
          ..write('keyGeneration: $keyGeneration, ')
          ..write('keyFingerprint: $keyFingerprint, ')
          ..write('firstSeenAt: $firstSeenAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ChannelViewStatesTable extends ChannelViewStates
    with TableInfo<$ChannelViewStatesTable, ChannelViewStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ChannelViewStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _groupCollapsedMeta = const VerificationMeta(
    'groupCollapsed',
  );
  @override
  late final GeneratedColumn<bool> groupCollapsed = GeneratedColumn<bool>(
    'group_collapsed',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("group_collapsed" IN (0, 1))',
    ),
  );
  static const VerificationMeta _postsShownInFullMeta = const VerificationMeta(
    'postsShownInFull',
  );
  @override
  late final GeneratedColumn<bool> postsShownInFull = GeneratedColumn<bool>(
    'posts_shown_in_full',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("posts_shown_in_full" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  @override
  List<GeneratedColumn> get $columns => [
    channelId,
    groupCollapsed,
    postsShownInFull,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'channel_view_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<ChannelViewStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('group_collapsed')) {
      context.handle(
        _groupCollapsedMeta,
        groupCollapsed.isAcceptableOrUnknown(
          data['group_collapsed']!,
          _groupCollapsedMeta,
        ),
      );
    } else if (isInserting) {
      context.missing(_groupCollapsedMeta);
    }
    if (data.containsKey('posts_shown_in_full')) {
      context.handle(
        _postsShownInFullMeta,
        postsShownInFull.isAcceptableOrUnknown(
          data['posts_shown_in_full']!,
          _postsShownInFullMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {channelId};
  @override
  ChannelViewStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ChannelViewStateRow(
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      groupCollapsed: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}group_collapsed'],
      )!,
      postsShownInFull: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}posts_shown_in_full'],
      )!,
    );
  }

  @override
  $ChannelViewStatesTable createAlias(String alias) {
    return $ChannelViewStatesTable(attachedDatabase, alias);
  }
}

class ChannelViewStateRow extends DataClass
    implements Insertable<ChannelViewStateRow> {
  /// The channel, canonical UUID text.
  final String channelId;

  /// Whether the thread group under the channel row is collapsed.
  final bool groupCollapsed;

  /// Whether the forum group shows every open post instead of the newest
  /// `ui.sidebar_forum_posts_visible` ("Show more", M4-46).
  final bool postsShownInFull;
  const ChannelViewStateRow({
    required this.channelId,
    required this.groupCollapsed,
    required this.postsShownInFull,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['channel_id'] = Variable<String>(channelId);
    map['group_collapsed'] = Variable<bool>(groupCollapsed);
    map['posts_shown_in_full'] = Variable<bool>(postsShownInFull);
    return map;
  }

  ChannelViewStatesCompanion toCompanion(bool nullToAbsent) {
    return ChannelViewStatesCompanion(
      channelId: Value(channelId),
      groupCollapsed: Value(groupCollapsed),
      postsShownInFull: Value(postsShownInFull),
    );
  }

  factory ChannelViewStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ChannelViewStateRow(
      channelId: serializer.fromJson<String>(json['channelId']),
      groupCollapsed: serializer.fromJson<bool>(json['groupCollapsed']),
      postsShownInFull: serializer.fromJson<bool>(json['postsShownInFull']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'channelId': serializer.toJson<String>(channelId),
      'groupCollapsed': serializer.toJson<bool>(groupCollapsed),
      'postsShownInFull': serializer.toJson<bool>(postsShownInFull),
    };
  }

  ChannelViewStateRow copyWith({
    String? channelId,
    bool? groupCollapsed,
    bool? postsShownInFull,
  }) => ChannelViewStateRow(
    channelId: channelId ?? this.channelId,
    groupCollapsed: groupCollapsed ?? this.groupCollapsed,
    postsShownInFull: postsShownInFull ?? this.postsShownInFull,
  );
  ChannelViewStateRow copyWithCompanion(ChannelViewStatesCompanion data) {
    return ChannelViewStateRow(
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      groupCollapsed: data.groupCollapsed.present
          ? data.groupCollapsed.value
          : this.groupCollapsed,
      postsShownInFull: data.postsShownInFull.present
          ? data.postsShownInFull.value
          : this.postsShownInFull,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ChannelViewStateRow(')
          ..write('channelId: $channelId, ')
          ..write('groupCollapsed: $groupCollapsed, ')
          ..write('postsShownInFull: $postsShownInFull')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(channelId, groupCollapsed, postsShownInFull);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ChannelViewStateRow &&
          other.channelId == this.channelId &&
          other.groupCollapsed == this.groupCollapsed &&
          other.postsShownInFull == this.postsShownInFull);
}

class ChannelViewStatesCompanion extends UpdateCompanion<ChannelViewStateRow> {
  final Value<String> channelId;
  final Value<bool> groupCollapsed;
  final Value<bool> postsShownInFull;
  final Value<int> rowid;
  const ChannelViewStatesCompanion({
    this.channelId = const Value.absent(),
    this.groupCollapsed = const Value.absent(),
    this.postsShownInFull = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ChannelViewStatesCompanion.insert({
    required String channelId,
    required bool groupCollapsed,
    this.postsShownInFull = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : channelId = Value(channelId),
       groupCollapsed = Value(groupCollapsed);
  static Insertable<ChannelViewStateRow> custom({
    Expression<String>? channelId,
    Expression<bool>? groupCollapsed,
    Expression<bool>? postsShownInFull,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (channelId != null) 'channel_id': channelId,
      if (groupCollapsed != null) 'group_collapsed': groupCollapsed,
      if (postsShownInFull != null) 'posts_shown_in_full': postsShownInFull,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ChannelViewStatesCompanion copyWith({
    Value<String>? channelId,
    Value<bool>? groupCollapsed,
    Value<bool>? postsShownInFull,
    Value<int>? rowid,
  }) {
    return ChannelViewStatesCompanion(
      channelId: channelId ?? this.channelId,
      groupCollapsed: groupCollapsed ?? this.groupCollapsed,
      postsShownInFull: postsShownInFull ?? this.postsShownInFull,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (groupCollapsed.present) {
      map['group_collapsed'] = Variable<bool>(groupCollapsed.value);
    }
    if (postsShownInFull.present) {
      map['posts_shown_in_full'] = Variable<bool>(postsShownInFull.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ChannelViewStatesCompanion(')
          ..write('channelId: $channelId, ')
          ..write('groupCollapsed: $groupCollapsed, ')
          ..write('postsShownInFull: $postsShownInFull, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ShellViewStatesTable extends ShellViewStates
    with TableInfo<$ShellViewStatesTable, ShellViewStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ShellViewStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<int> id = GeneratedColumn<int>(
    'id',
    aliasedName,
    false,
    check: () => id.equals(1),
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _overviewPinnedMeta = const VerificationMeta(
    'overviewPinned',
  );
  @override
  late final GeneratedColumn<bool> overviewPinned = GeneratedColumn<bool>(
    'overview_pinned',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("overview_pinned" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  static const VerificationMeta _channelColumnHiddenMeta =
      const VerificationMeta('channelColumnHidden');
  @override
  late final GeneratedColumn<bool> channelColumnHidden = GeneratedColumn<bool>(
    'channel_column_hidden',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("channel_column_hidden" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  static const VerificationMeta _sessionColumnHiddenMeta =
      const VerificationMeta('sessionColumnHidden');
  @override
  late final GeneratedColumn<bool> sessionColumnHidden = GeneratedColumn<bool>(
    'session_column_hidden',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("session_column_hidden" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  static const VerificationMeta _textThreadSessionShownMeta =
      const VerificationMeta('textThreadSessionShown');
  @override
  late final GeneratedColumn<bool> textThreadSessionShown =
      GeneratedColumn<bool>(
        'text_thread_session_shown',
        aliasedName,
        false,
        type: DriftSqlType.bool,
        requiredDuringInsert: false,
        defaultConstraints: GeneratedColumn.constraintIsAlways(
          'CHECK ("text_thread_session_shown" IN (0, 1))',
        ),
        defaultValue: const Constant(false),
      );
  static const VerificationMeta _codeBlocksUnwrappedMeta =
      const VerificationMeta('codeBlocksUnwrapped');
  @override
  late final GeneratedColumn<bool> codeBlocksUnwrapped = GeneratedColumn<bool>(
    'code_blocks_unwrapped',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("code_blocks_unwrapped" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    overviewPinned,
    channelColumnHidden,
    sessionColumnHidden,
    textThreadSessionShown,
    codeBlocksUnwrapped,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'shell_view_state';
  @override
  VerificationContext validateIntegrity(
    Insertable<ShellViewStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    }
    if (data.containsKey('overview_pinned')) {
      context.handle(
        _overviewPinnedMeta,
        overviewPinned.isAcceptableOrUnknown(
          data['overview_pinned']!,
          _overviewPinnedMeta,
        ),
      );
    }
    if (data.containsKey('channel_column_hidden')) {
      context.handle(
        _channelColumnHiddenMeta,
        channelColumnHidden.isAcceptableOrUnknown(
          data['channel_column_hidden']!,
          _channelColumnHiddenMeta,
        ),
      );
    }
    if (data.containsKey('session_column_hidden')) {
      context.handle(
        _sessionColumnHiddenMeta,
        sessionColumnHidden.isAcceptableOrUnknown(
          data['session_column_hidden']!,
          _sessionColumnHiddenMeta,
        ),
      );
    }
    if (data.containsKey('text_thread_session_shown')) {
      context.handle(
        _textThreadSessionShownMeta,
        textThreadSessionShown.isAcceptableOrUnknown(
          data['text_thread_session_shown']!,
          _textThreadSessionShownMeta,
        ),
      );
    }
    if (data.containsKey('code_blocks_unwrapped')) {
      context.handle(
        _codeBlocksUnwrappedMeta,
        codeBlocksUnwrapped.isAcceptableOrUnknown(
          data['code_blocks_unwrapped']!,
          _codeBlocksUnwrappedMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  ShellViewStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ShellViewStateRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}id'],
      )!,
      overviewPinned: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}overview_pinned'],
      )!,
      channelColumnHidden: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}channel_column_hidden'],
      )!,
      sessionColumnHidden: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}session_column_hidden'],
      )!,
      textThreadSessionShown: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}text_thread_session_shown'],
      )!,
      codeBlocksUnwrapped: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}code_blocks_unwrapped'],
      )!,
    );
  }

  @override
  $ShellViewStatesTable createAlias(String alias) {
    return $ShellViewStatesTable(attachedDatabase, alias);
  }
}

class ShellViewStateRow extends DataClass
    implements Insertable<ShellViewStateRow> {
  /// Always 1: the table holds one row.
  final int id;

  /// Whether the forum overview D15 is pinned as a column next to the history.
  final bool overviewPinned;

  /// Whether the channel column next to an open thread is hidden, so the thread takes the
  /// whole content width (01 D1, D2; M4-42): the main history of a text channel, or the pinned
  /// overview of a forum.
  final bool channelColumnHidden;

  /// Whether the person hid the session column where it shows by default (01 D1, D2; M4-45):
  /// next to a forum post and next to a main history alone.
  final bool sessionColumnHidden;

  /// Whether the person showed the session column next to a thread of a text channel, where it
  /// is collapsed by default (01 D2; M4-45).
  final bool textThreadSessionShown;

  /// Whether the person switched the code blocks of messages to one line per line with a
  /// horizontal scroll ("Wrap lines" off, 01 6.14 item 1; M4-49); by default long lines wrap.
  final bool codeBlocksUnwrapped;
  const ShellViewStateRow({
    required this.id,
    required this.overviewPinned,
    required this.channelColumnHidden,
    required this.sessionColumnHidden,
    required this.textThreadSessionShown,
    required this.codeBlocksUnwrapped,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<int>(id);
    map['overview_pinned'] = Variable<bool>(overviewPinned);
    map['channel_column_hidden'] = Variable<bool>(channelColumnHidden);
    map['session_column_hidden'] = Variable<bool>(sessionColumnHidden);
    map['text_thread_session_shown'] = Variable<bool>(textThreadSessionShown);
    map['code_blocks_unwrapped'] = Variable<bool>(codeBlocksUnwrapped);
    return map;
  }

  ShellViewStatesCompanion toCompanion(bool nullToAbsent) {
    return ShellViewStatesCompanion(
      id: Value(id),
      overviewPinned: Value(overviewPinned),
      channelColumnHidden: Value(channelColumnHidden),
      sessionColumnHidden: Value(sessionColumnHidden),
      textThreadSessionShown: Value(textThreadSessionShown),
      codeBlocksUnwrapped: Value(codeBlocksUnwrapped),
    );
  }

  factory ShellViewStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ShellViewStateRow(
      id: serializer.fromJson<int>(json['id']),
      overviewPinned: serializer.fromJson<bool>(json['overviewPinned']),
      channelColumnHidden: serializer.fromJson<bool>(
        json['channelColumnHidden'],
      ),
      sessionColumnHidden: serializer.fromJson<bool>(
        json['sessionColumnHidden'],
      ),
      textThreadSessionShown: serializer.fromJson<bool>(
        json['textThreadSessionShown'],
      ),
      codeBlocksUnwrapped: serializer.fromJson<bool>(
        json['codeBlocksUnwrapped'],
      ),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<int>(id),
      'overviewPinned': serializer.toJson<bool>(overviewPinned),
      'channelColumnHidden': serializer.toJson<bool>(channelColumnHidden),
      'sessionColumnHidden': serializer.toJson<bool>(sessionColumnHidden),
      'textThreadSessionShown': serializer.toJson<bool>(textThreadSessionShown),
      'codeBlocksUnwrapped': serializer.toJson<bool>(codeBlocksUnwrapped),
    };
  }

  ShellViewStateRow copyWith({
    int? id,
    bool? overviewPinned,
    bool? channelColumnHidden,
    bool? sessionColumnHidden,
    bool? textThreadSessionShown,
    bool? codeBlocksUnwrapped,
  }) => ShellViewStateRow(
    id: id ?? this.id,
    overviewPinned: overviewPinned ?? this.overviewPinned,
    channelColumnHidden: channelColumnHidden ?? this.channelColumnHidden,
    sessionColumnHidden: sessionColumnHidden ?? this.sessionColumnHidden,
    textThreadSessionShown:
        textThreadSessionShown ?? this.textThreadSessionShown,
    codeBlocksUnwrapped: codeBlocksUnwrapped ?? this.codeBlocksUnwrapped,
  );
  ShellViewStateRow copyWithCompanion(ShellViewStatesCompanion data) {
    return ShellViewStateRow(
      id: data.id.present ? data.id.value : this.id,
      overviewPinned: data.overviewPinned.present
          ? data.overviewPinned.value
          : this.overviewPinned,
      channelColumnHidden: data.channelColumnHidden.present
          ? data.channelColumnHidden.value
          : this.channelColumnHidden,
      sessionColumnHidden: data.sessionColumnHidden.present
          ? data.sessionColumnHidden.value
          : this.sessionColumnHidden,
      textThreadSessionShown: data.textThreadSessionShown.present
          ? data.textThreadSessionShown.value
          : this.textThreadSessionShown,
      codeBlocksUnwrapped: data.codeBlocksUnwrapped.present
          ? data.codeBlocksUnwrapped.value
          : this.codeBlocksUnwrapped,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ShellViewStateRow(')
          ..write('id: $id, ')
          ..write('overviewPinned: $overviewPinned, ')
          ..write('channelColumnHidden: $channelColumnHidden, ')
          ..write('sessionColumnHidden: $sessionColumnHidden, ')
          ..write('textThreadSessionShown: $textThreadSessionShown, ')
          ..write('codeBlocksUnwrapped: $codeBlocksUnwrapped')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    overviewPinned,
    channelColumnHidden,
    sessionColumnHidden,
    textThreadSessionShown,
    codeBlocksUnwrapped,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ShellViewStateRow &&
          other.id == this.id &&
          other.overviewPinned == this.overviewPinned &&
          other.channelColumnHidden == this.channelColumnHidden &&
          other.sessionColumnHidden == this.sessionColumnHidden &&
          other.textThreadSessionShown == this.textThreadSessionShown &&
          other.codeBlocksUnwrapped == this.codeBlocksUnwrapped);
}

class ShellViewStatesCompanion extends UpdateCompanion<ShellViewStateRow> {
  final Value<int> id;
  final Value<bool> overviewPinned;
  final Value<bool> channelColumnHidden;
  final Value<bool> sessionColumnHidden;
  final Value<bool> textThreadSessionShown;
  final Value<bool> codeBlocksUnwrapped;
  const ShellViewStatesCompanion({
    this.id = const Value.absent(),
    this.overviewPinned = const Value.absent(),
    this.channelColumnHidden = const Value.absent(),
    this.sessionColumnHidden = const Value.absent(),
    this.textThreadSessionShown = const Value.absent(),
    this.codeBlocksUnwrapped = const Value.absent(),
  });
  ShellViewStatesCompanion.insert({
    this.id = const Value.absent(),
    this.overviewPinned = const Value.absent(),
    this.channelColumnHidden = const Value.absent(),
    this.sessionColumnHidden = const Value.absent(),
    this.textThreadSessionShown = const Value.absent(),
    this.codeBlocksUnwrapped = const Value.absent(),
  });
  static Insertable<ShellViewStateRow> custom({
    Expression<int>? id,
    Expression<bool>? overviewPinned,
    Expression<bool>? channelColumnHidden,
    Expression<bool>? sessionColumnHidden,
    Expression<bool>? textThreadSessionShown,
    Expression<bool>? codeBlocksUnwrapped,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (overviewPinned != null) 'overview_pinned': overviewPinned,
      if (channelColumnHidden != null)
        'channel_column_hidden': channelColumnHidden,
      if (sessionColumnHidden != null)
        'session_column_hidden': sessionColumnHidden,
      if (textThreadSessionShown != null)
        'text_thread_session_shown': textThreadSessionShown,
      if (codeBlocksUnwrapped != null)
        'code_blocks_unwrapped': codeBlocksUnwrapped,
    });
  }

  ShellViewStatesCompanion copyWith({
    Value<int>? id,
    Value<bool>? overviewPinned,
    Value<bool>? channelColumnHidden,
    Value<bool>? sessionColumnHidden,
    Value<bool>? textThreadSessionShown,
    Value<bool>? codeBlocksUnwrapped,
  }) {
    return ShellViewStatesCompanion(
      id: id ?? this.id,
      overviewPinned: overviewPinned ?? this.overviewPinned,
      channelColumnHidden: channelColumnHidden ?? this.channelColumnHidden,
      sessionColumnHidden: sessionColumnHidden ?? this.sessionColumnHidden,
      textThreadSessionShown:
          textThreadSessionShown ?? this.textThreadSessionShown,
      codeBlocksUnwrapped: codeBlocksUnwrapped ?? this.codeBlocksUnwrapped,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<int>(id.value);
    }
    if (overviewPinned.present) {
      map['overview_pinned'] = Variable<bool>(overviewPinned.value);
    }
    if (channelColumnHidden.present) {
      map['channel_column_hidden'] = Variable<bool>(channelColumnHidden.value);
    }
    if (sessionColumnHidden.present) {
      map['session_column_hidden'] = Variable<bool>(sessionColumnHidden.value);
    }
    if (textThreadSessionShown.present) {
      map['text_thread_session_shown'] = Variable<bool>(
        textThreadSessionShown.value,
      );
    }
    if (codeBlocksUnwrapped.present) {
      map['code_blocks_unwrapped'] = Variable<bool>(codeBlocksUnwrapped.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ShellViewStatesCompanion(')
          ..write('id: $id, ')
          ..write('overviewPinned: $overviewPinned, ')
          ..write('channelColumnHidden: $channelColumnHidden, ')
          ..write('sessionColumnHidden: $sessionColumnHidden, ')
          ..write('textThreadSessionShown: $textThreadSessionShown, ')
          ..write('codeBlocksUnwrapped: $codeBlocksUnwrapped')
          ..write(')'))
        .toString();
  }
}

class $SpaceViewStatesTable extends SpaceViewStates
    with TableInfo<$SpaceViewStatesTable, SpaceViewStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $SpaceViewStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _spaceIdMeta = const VerificationMeta(
    'spaceId',
  );
  @override
  late final GeneratedColumn<String> spaceId = GeneratedColumn<String>(
    'space_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _collapsedMeta = const VerificationMeta(
    'collapsed',
  );
  @override
  late final GeneratedColumn<bool> collapsed = GeneratedColumn<bool>(
    'collapsed',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: true,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("collapsed" IN (0, 1))',
    ),
  );
  static const VerificationMeta _archivedExpandedMeta = const VerificationMeta(
    'archivedExpanded',
  );
  @override
  late final GeneratedColumn<bool> archivedExpanded = GeneratedColumn<bool>(
    'archived_expanded',
    aliasedName,
    false,
    type: DriftSqlType.bool,
    requiredDuringInsert: false,
    defaultConstraints: GeneratedColumn.constraintIsAlways(
      'CHECK ("archived_expanded" IN (0, 1))',
    ),
    defaultValue: const Constant(false),
  );
  @override
  List<GeneratedColumn> get $columns => [spaceId, collapsed, archivedExpanded];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'space_view_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<SpaceViewStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('space_id')) {
      context.handle(
        _spaceIdMeta,
        spaceId.isAcceptableOrUnknown(data['space_id']!, _spaceIdMeta),
      );
    } else if (isInserting) {
      context.missing(_spaceIdMeta);
    }
    if (data.containsKey('collapsed')) {
      context.handle(
        _collapsedMeta,
        collapsed.isAcceptableOrUnknown(data['collapsed']!, _collapsedMeta),
      );
    } else if (isInserting) {
      context.missing(_collapsedMeta);
    }
    if (data.containsKey('archived_expanded')) {
      context.handle(
        _archivedExpandedMeta,
        archivedExpanded.isAcceptableOrUnknown(
          data['archived_expanded']!,
          _archivedExpandedMeta,
        ),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {spaceId};
  @override
  SpaceViewStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SpaceViewStateRow(
      spaceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}space_id'],
      )!,
      collapsed: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}collapsed'],
      )!,
      archivedExpanded: attachedDatabase.typeMapping.read(
        DriftSqlType.bool,
        data['${effectivePrefix}archived_expanded'],
      )!,
    );
  }

  @override
  $SpaceViewStatesTable createAlias(String alias) {
    return $SpaceViewStatesTable(attachedDatabase, alias);
  }
}

class SpaceViewStateRow extends DataClass
    implements Insertable<SpaceViewStateRow> {
  /// The space, canonical UUID text.
  final String spaceId;

  /// Whether the space is collapsed.
  final bool collapsed;

  /// Whether the section "Archived (n)" at the bottom of the space is expanded on this device
  /// (01 6.22 item 2, PROJ-ARCHIVE); collapsed by default, like the Done section of a forum.
  final bool archivedExpanded;
  const SpaceViewStateRow({
    required this.spaceId,
    required this.collapsed,
    required this.archivedExpanded,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['space_id'] = Variable<String>(spaceId);
    map['collapsed'] = Variable<bool>(collapsed);
    map['archived_expanded'] = Variable<bool>(archivedExpanded);
    return map;
  }

  SpaceViewStatesCompanion toCompanion(bool nullToAbsent) {
    return SpaceViewStatesCompanion(
      spaceId: Value(spaceId),
      collapsed: Value(collapsed),
      archivedExpanded: Value(archivedExpanded),
    );
  }

  factory SpaceViewStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SpaceViewStateRow(
      spaceId: serializer.fromJson<String>(json['spaceId']),
      collapsed: serializer.fromJson<bool>(json['collapsed']),
      archivedExpanded: serializer.fromJson<bool>(json['archivedExpanded']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'spaceId': serializer.toJson<String>(spaceId),
      'collapsed': serializer.toJson<bool>(collapsed),
      'archivedExpanded': serializer.toJson<bool>(archivedExpanded),
    };
  }

  SpaceViewStateRow copyWith({
    String? spaceId,
    bool? collapsed,
    bool? archivedExpanded,
  }) => SpaceViewStateRow(
    spaceId: spaceId ?? this.spaceId,
    collapsed: collapsed ?? this.collapsed,
    archivedExpanded: archivedExpanded ?? this.archivedExpanded,
  );
  SpaceViewStateRow copyWithCompanion(SpaceViewStatesCompanion data) {
    return SpaceViewStateRow(
      spaceId: data.spaceId.present ? data.spaceId.value : this.spaceId,
      collapsed: data.collapsed.present ? data.collapsed.value : this.collapsed,
      archivedExpanded: data.archivedExpanded.present
          ? data.archivedExpanded.value
          : this.archivedExpanded,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SpaceViewStateRow(')
          ..write('spaceId: $spaceId, ')
          ..write('collapsed: $collapsed, ')
          ..write('archivedExpanded: $archivedExpanded')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(spaceId, collapsed, archivedExpanded);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SpaceViewStateRow &&
          other.spaceId == this.spaceId &&
          other.collapsed == this.collapsed &&
          other.archivedExpanded == this.archivedExpanded);
}

class SpaceViewStatesCompanion extends UpdateCompanion<SpaceViewStateRow> {
  final Value<String> spaceId;
  final Value<bool> collapsed;
  final Value<bool> archivedExpanded;
  final Value<int> rowid;
  const SpaceViewStatesCompanion({
    this.spaceId = const Value.absent(),
    this.collapsed = const Value.absent(),
    this.archivedExpanded = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  SpaceViewStatesCompanion.insert({
    required String spaceId,
    required bool collapsed,
    this.archivedExpanded = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : spaceId = Value(spaceId),
       collapsed = Value(collapsed);
  static Insertable<SpaceViewStateRow> custom({
    Expression<String>? spaceId,
    Expression<bool>? collapsed,
    Expression<bool>? archivedExpanded,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (spaceId != null) 'space_id': spaceId,
      if (collapsed != null) 'collapsed': collapsed,
      if (archivedExpanded != null) 'archived_expanded': archivedExpanded,
      if (rowid != null) 'rowid': rowid,
    });
  }

  SpaceViewStatesCompanion copyWith({
    Value<String>? spaceId,
    Value<bool>? collapsed,
    Value<bool>? archivedExpanded,
    Value<int>? rowid,
  }) {
    return SpaceViewStatesCompanion(
      spaceId: spaceId ?? this.spaceId,
      collapsed: collapsed ?? this.collapsed,
      archivedExpanded: archivedExpanded ?? this.archivedExpanded,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (spaceId.present) {
      map['space_id'] = Variable<String>(spaceId.value);
    }
    if (collapsed.present) {
      map['collapsed'] = Variable<bool>(collapsed.value);
    }
    if (archivedExpanded.present) {
      map['archived_expanded'] = Variable<bool>(archivedExpanded.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SpaceViewStatesCompanion(')
          ..write('spaceId: $spaceId, ')
          ..write('collapsed: $collapsed, ')
          ..write('archivedExpanded: $archivedExpanded, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $ThreadSeenStatesTable extends ThreadSeenStates
    with TableInfo<$ThreadSeenStatesTable, ThreadSeenStateRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $ThreadSeenStatesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _runIdMeta = const VerificationMeta('runId');
  @override
  late final GeneratedColumn<String> runId = GeneratedColumn<String>(
    'run_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _runStateMeta = const VerificationMeta(
    'runState',
  );
  @override
  late final GeneratedColumn<String> runState = GeneratedColumn<String>(
    'run_state',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [threadId, runId, runState];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'thread_seen_states';
  @override
  VerificationContext validateIntegrity(
    Insertable<ThreadSeenStateRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('run_id')) {
      context.handle(
        _runIdMeta,
        runId.isAcceptableOrUnknown(data['run_id']!, _runIdMeta),
      );
    } else if (isInserting) {
      context.missing(_runIdMeta);
    }
    if (data.containsKey('run_state')) {
      context.handle(
        _runStateMeta,
        runState.isAcceptableOrUnknown(data['run_state']!, _runStateMeta),
      );
    } else if (isInserting) {
      context.missing(_runStateMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {threadId};
  @override
  ThreadSeenStateRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return ThreadSeenStateRow(
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      runId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}run_id'],
      )!,
      runState: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}run_state'],
      )!,
    );
  }

  @override
  $ThreadSeenStatesTable createAlias(String alias) {
    return $ThreadSeenStatesTable(attachedDatabase, alias);
  }
}

class ThreadSeenStateRow extends DataClass
    implements Insertable<ThreadSeenStateRow> {
  /// The thread, canonical UUID text.
  final String threadId;

  /// The newest run of the thread when the person last saw it, canonical UUID text.
  final String runId;

  /// The state of that run then (`RunState.code`).
  final String runState;
  const ThreadSeenStateRow({
    required this.threadId,
    required this.runId,
    required this.runState,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['thread_id'] = Variable<String>(threadId);
    map['run_id'] = Variable<String>(runId);
    map['run_state'] = Variable<String>(runState);
    return map;
  }

  ThreadSeenStatesCompanion toCompanion(bool nullToAbsent) {
    return ThreadSeenStatesCompanion(
      threadId: Value(threadId),
      runId: Value(runId),
      runState: Value(runState),
    );
  }

  factory ThreadSeenStateRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return ThreadSeenStateRow(
      threadId: serializer.fromJson<String>(json['threadId']),
      runId: serializer.fromJson<String>(json['runId']),
      runState: serializer.fromJson<String>(json['runState']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'threadId': serializer.toJson<String>(threadId),
      'runId': serializer.toJson<String>(runId),
      'runState': serializer.toJson<String>(runState),
    };
  }

  ThreadSeenStateRow copyWith({
    String? threadId,
    String? runId,
    String? runState,
  }) => ThreadSeenStateRow(
    threadId: threadId ?? this.threadId,
    runId: runId ?? this.runId,
    runState: runState ?? this.runState,
  );
  ThreadSeenStateRow copyWithCompanion(ThreadSeenStatesCompanion data) {
    return ThreadSeenStateRow(
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      runId: data.runId.present ? data.runId.value : this.runId,
      runState: data.runState.present ? data.runState.value : this.runState,
    );
  }

  @override
  String toString() {
    return (StringBuffer('ThreadSeenStateRow(')
          ..write('threadId: $threadId, ')
          ..write('runId: $runId, ')
          ..write('runState: $runState')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(threadId, runId, runState);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is ThreadSeenStateRow &&
          other.threadId == this.threadId &&
          other.runId == this.runId &&
          other.runState == this.runState);
}

class ThreadSeenStatesCompanion extends UpdateCompanion<ThreadSeenStateRow> {
  final Value<String> threadId;
  final Value<String> runId;
  final Value<String> runState;
  final Value<int> rowid;
  const ThreadSeenStatesCompanion({
    this.threadId = const Value.absent(),
    this.runId = const Value.absent(),
    this.runState = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  ThreadSeenStatesCompanion.insert({
    required String threadId,
    required String runId,
    required String runState,
    this.rowid = const Value.absent(),
  }) : threadId = Value(threadId),
       runId = Value(runId),
       runState = Value(runState);
  static Insertable<ThreadSeenStateRow> custom({
    Expression<String>? threadId,
    Expression<String>? runId,
    Expression<String>? runState,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (threadId != null) 'thread_id': threadId,
      if (runId != null) 'run_id': runId,
      if (runState != null) 'run_state': runState,
      if (rowid != null) 'rowid': rowid,
    });
  }

  ThreadSeenStatesCompanion copyWith({
    Value<String>? threadId,
    Value<String>? runId,
    Value<String>? runState,
    Value<int>? rowid,
  }) {
    return ThreadSeenStatesCompanion(
      threadId: threadId ?? this.threadId,
      runId: runId ?? this.runId,
      runState: runState ?? this.runState,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (runId.present) {
      map['run_id'] = Variable<String>(runId.value);
    }
    if (runState.present) {
      map['run_state'] = Variable<String>(runState.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('ThreadSeenStatesCompanion(')
          ..write('threadId: $threadId, ')
          ..write('runId: $runId, ')
          ..write('runState: $runState, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $SearchRowsTable extends SearchRows
    with TableInfo<$SearchRowsTable, SearchRowRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $SearchRowsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<int> id = GeneratedColumn<int>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _targetIdMeta = const VerificationMeta(
    'targetId',
  );
  @override
  late final GeneratedColumn<String> targetId = GeneratedColumn<String>(
    'target_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _threadIdMeta = const VerificationMeta(
    'threadId',
  );
  @override
  late final GeneratedColumn<String> threadId = GeneratedColumn<String>(
    'thread_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _channelIdMeta = const VerificationMeta(
    'channelId',
  );
  @override
  late final GeneratedColumn<String> channelId = GeneratedColumn<String>(
    'channel_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _spaceIdMeta = const VerificationMeta(
    'spaceId',
  );
  @override
  late final GeneratedColumn<String> spaceId = GeneratedColumn<String>(
    'space_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    kind,
    targetId,
    threadId,
    channelId,
    spaceId,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'search_rows';
  @override
  VerificationContext validateIntegrity(
    Insertable<SearchRowRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    }
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('target_id')) {
      context.handle(
        _targetIdMeta,
        targetId.isAcceptableOrUnknown(data['target_id']!, _targetIdMeta),
      );
    } else if (isInserting) {
      context.missing(_targetIdMeta);
    }
    if (data.containsKey('thread_id')) {
      context.handle(
        _threadIdMeta,
        threadId.isAcceptableOrUnknown(data['thread_id']!, _threadIdMeta),
      );
    } else if (isInserting) {
      context.missing(_threadIdMeta);
    }
    if (data.containsKey('channel_id')) {
      context.handle(
        _channelIdMeta,
        channelId.isAcceptableOrUnknown(data['channel_id']!, _channelIdMeta),
      );
    } else if (isInserting) {
      context.missing(_channelIdMeta);
    }
    if (data.containsKey('space_id')) {
      context.handle(
        _spaceIdMeta,
        spaceId.isAcceptableOrUnknown(data['space_id']!, _spaceIdMeta),
      );
    } else if (isInserting) {
      context.missing(_spaceIdMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  SearchRowRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return SearchRowRow(
      id: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}id'],
      )!,
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      targetId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_id'],
      )!,
      threadId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}thread_id'],
      )!,
      channelId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}channel_id'],
      )!,
      spaceId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}space_id'],
      )!,
    );
  }

  @override
  $SearchRowsTable createAlias(String alias) {
    return $SearchRowsTable(attachedDatabase, alias);
  }
}

class SearchRowRow extends DataClass implements Insertable<SearchRowRow> {
  /// The `rowid` of the row in `search_index`.
  final int id;

  /// `search_index.kind` (`SearchKind.code`).
  final String kind;

  /// `search_index.target_id`: the message, the thread or the file.
  final String targetId;

  /// `search_index.thread_id`.
  final String threadId;

  /// `search_index.channel_id`.
  final String channelId;

  /// `search_index.space_id`; empty for a row outside a space.
  final String spaceId;
  const SearchRowRow({
    required this.id,
    required this.kind,
    required this.targetId,
    required this.threadId,
    required this.channelId,
    required this.spaceId,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<int>(id);
    map['kind'] = Variable<String>(kind);
    map['target_id'] = Variable<String>(targetId);
    map['thread_id'] = Variable<String>(threadId);
    map['channel_id'] = Variable<String>(channelId);
    map['space_id'] = Variable<String>(spaceId);
    return map;
  }

  SearchRowsCompanion toCompanion(bool nullToAbsent) {
    return SearchRowsCompanion(
      id: Value(id),
      kind: Value(kind),
      targetId: Value(targetId),
      threadId: Value(threadId),
      channelId: Value(channelId),
      spaceId: Value(spaceId),
    );
  }

  factory SearchRowRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return SearchRowRow(
      id: serializer.fromJson<int>(json['id']),
      kind: serializer.fromJson<String>(json['kind']),
      targetId: serializer.fromJson<String>(json['targetId']),
      threadId: serializer.fromJson<String>(json['threadId']),
      channelId: serializer.fromJson<String>(json['channelId']),
      spaceId: serializer.fromJson<String>(json['spaceId']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<int>(id),
      'kind': serializer.toJson<String>(kind),
      'targetId': serializer.toJson<String>(targetId),
      'threadId': serializer.toJson<String>(threadId),
      'channelId': serializer.toJson<String>(channelId),
      'spaceId': serializer.toJson<String>(spaceId),
    };
  }

  SearchRowRow copyWith({
    int? id,
    String? kind,
    String? targetId,
    String? threadId,
    String? channelId,
    String? spaceId,
  }) => SearchRowRow(
    id: id ?? this.id,
    kind: kind ?? this.kind,
    targetId: targetId ?? this.targetId,
    threadId: threadId ?? this.threadId,
    channelId: channelId ?? this.channelId,
    spaceId: spaceId ?? this.spaceId,
  );
  SearchRowRow copyWithCompanion(SearchRowsCompanion data) {
    return SearchRowRow(
      id: data.id.present ? data.id.value : this.id,
      kind: data.kind.present ? data.kind.value : this.kind,
      targetId: data.targetId.present ? data.targetId.value : this.targetId,
      threadId: data.threadId.present ? data.threadId.value : this.threadId,
      channelId: data.channelId.present ? data.channelId.value : this.channelId,
      spaceId: data.spaceId.present ? data.spaceId.value : this.spaceId,
    );
  }

  @override
  String toString() {
    return (StringBuffer('SearchRowRow(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('spaceId: $spaceId')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode =>
      Object.hash(id, kind, targetId, threadId, channelId, spaceId);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is SearchRowRow &&
          other.id == this.id &&
          other.kind == this.kind &&
          other.targetId == this.targetId &&
          other.threadId == this.threadId &&
          other.channelId == this.channelId &&
          other.spaceId == this.spaceId);
}

class SearchRowsCompanion extends UpdateCompanion<SearchRowRow> {
  final Value<int> id;
  final Value<String> kind;
  final Value<String> targetId;
  final Value<String> threadId;
  final Value<String> channelId;
  final Value<String> spaceId;
  const SearchRowsCompanion({
    this.id = const Value.absent(),
    this.kind = const Value.absent(),
    this.targetId = const Value.absent(),
    this.threadId = const Value.absent(),
    this.channelId = const Value.absent(),
    this.spaceId = const Value.absent(),
  });
  SearchRowsCompanion.insert({
    this.id = const Value.absent(),
    required String kind,
    required String targetId,
    required String threadId,
    required String channelId,
    required String spaceId,
  }) : kind = Value(kind),
       targetId = Value(targetId),
       threadId = Value(threadId),
       channelId = Value(channelId),
       spaceId = Value(spaceId);
  static Insertable<SearchRowRow> custom({
    Expression<int>? id,
    Expression<String>? kind,
    Expression<String>? targetId,
    Expression<String>? threadId,
    Expression<String>? channelId,
    Expression<String>? spaceId,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (kind != null) 'kind': kind,
      if (targetId != null) 'target_id': targetId,
      if (threadId != null) 'thread_id': threadId,
      if (channelId != null) 'channel_id': channelId,
      if (spaceId != null) 'space_id': spaceId,
    });
  }

  SearchRowsCompanion copyWith({
    Value<int>? id,
    Value<String>? kind,
    Value<String>? targetId,
    Value<String>? threadId,
    Value<String>? channelId,
    Value<String>? spaceId,
  }) {
    return SearchRowsCompanion(
      id: id ?? this.id,
      kind: kind ?? this.kind,
      targetId: targetId ?? this.targetId,
      threadId: threadId ?? this.threadId,
      channelId: channelId ?? this.channelId,
      spaceId: spaceId ?? this.spaceId,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<int>(id.value);
    }
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (targetId.present) {
      map['target_id'] = Variable<String>(targetId.value);
    }
    if (threadId.present) {
      map['thread_id'] = Variable<String>(threadId.value);
    }
    if (channelId.present) {
      map['channel_id'] = Variable<String>(channelId.value);
    }
    if (spaceId.present) {
      map['space_id'] = Variable<String>(spaceId.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('SearchRowsCompanion(')
          ..write('id: $id, ')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('threadId: $threadId, ')
          ..write('channelId: $channelId, ')
          ..write('spaceId: $spaceId')
          ..write(')'))
        .toString();
  }
}

class $PendingReadsTable extends PendingReads
    with TableInfo<$PendingReadsTable, PendingReadRow> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $PendingReadsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _kindMeta = const VerificationMeta('kind');
  @override
  late final GeneratedColumn<String> kind = GeneratedColumn<String>(
    'kind',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _targetIdMeta = const VerificationMeta(
    'targetId',
  );
  @override
  late final GeneratedColumn<String> targetId = GeneratedColumn<String>(
    'target_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _seqMeta = const VerificationMeta('seq');
  @override
  late final GeneratedColumn<int> seq = GeneratedColumn<int>(
    'seq',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _argsMeta = const VerificationMeta('args');
  @override
  late final GeneratedColumn<String> args = GeneratedColumn<String>(
    'args',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [kind, targetId, seq, args];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'pending_reads';
  @override
  VerificationContext validateIntegrity(
    Insertable<PendingReadRow> instance, {
    bool isInserting = false,
  }) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('kind')) {
      context.handle(
        _kindMeta,
        kind.isAcceptableOrUnknown(data['kind']!, _kindMeta),
      );
    } else if (isInserting) {
      context.missing(_kindMeta);
    }
    if (data.containsKey('target_id')) {
      context.handle(
        _targetIdMeta,
        targetId.isAcceptableOrUnknown(data['target_id']!, _targetIdMeta),
      );
    } else if (isInserting) {
      context.missing(_targetIdMeta);
    }
    if (data.containsKey('seq')) {
      context.handle(
        _seqMeta,
        seq.isAcceptableOrUnknown(data['seq']!, _seqMeta),
      );
    } else if (isInserting) {
      context.missing(_seqMeta);
    }
    if (data.containsKey('args')) {
      context.handle(
        _argsMeta,
        args.isAcceptableOrUnknown(data['args']!, _argsMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {kind, targetId};
  @override
  PendingReadRow map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return PendingReadRow(
      kind: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}kind'],
      )!,
      targetId: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}target_id'],
      )!,
      seq: attachedDatabase.typeMapping.read(
        DriftSqlType.int,
        data['${effectivePrefix}seq'],
      )!,
      args: attachedDatabase.typeMapping.read(
        DriftSqlType.string,
        data['${effectivePrefix}args'],
      ),
    );
  }

  @override
  $PendingReadsTable createAlias(String alias) {
    return $PendingReadsTable(attachedDatabase, alias);
  }
}

class PendingReadRow extends DataClass implements Insertable<PendingReadRow> {
  /// The read, for example `channel.structure` or `message`.
  final String kind;

  /// The object of the read; empty when the read has none.
  final String targetId;

  /// The highest global `seq` (of an event, or the `head_seq` of a snapshot) that asked for
  /// the read.
  final int seq;

  /// Arguments of the read as JSON text, or null.
  final String? args;
  const PendingReadRow({
    required this.kind,
    required this.targetId,
    required this.seq,
    this.args,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['kind'] = Variable<String>(kind);
    map['target_id'] = Variable<String>(targetId);
    map['seq'] = Variable<int>(seq);
    if (!nullToAbsent || args != null) {
      map['args'] = Variable<String>(args);
    }
    return map;
  }

  PendingReadsCompanion toCompanion(bool nullToAbsent) {
    return PendingReadsCompanion(
      kind: Value(kind),
      targetId: Value(targetId),
      seq: Value(seq),
      args: args == null && nullToAbsent ? const Value.absent() : Value(args),
    );
  }

  factory PendingReadRow.fromJson(
    Map<String, dynamic> json, {
    ValueSerializer? serializer,
  }) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return PendingReadRow(
      kind: serializer.fromJson<String>(json['kind']),
      targetId: serializer.fromJson<String>(json['targetId']),
      seq: serializer.fromJson<int>(json['seq']),
      args: serializer.fromJson<String?>(json['args']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'kind': serializer.toJson<String>(kind),
      'targetId': serializer.toJson<String>(targetId),
      'seq': serializer.toJson<int>(seq),
      'args': serializer.toJson<String?>(args),
    };
  }

  PendingReadRow copyWith({
    String? kind,
    String? targetId,
    int? seq,
    Value<String?> args = const Value.absent(),
  }) => PendingReadRow(
    kind: kind ?? this.kind,
    targetId: targetId ?? this.targetId,
    seq: seq ?? this.seq,
    args: args.present ? args.value : this.args,
  );
  PendingReadRow copyWithCompanion(PendingReadsCompanion data) {
    return PendingReadRow(
      kind: data.kind.present ? data.kind.value : this.kind,
      targetId: data.targetId.present ? data.targetId.value : this.targetId,
      seq: data.seq.present ? data.seq.value : this.seq,
      args: data.args.present ? data.args.value : this.args,
    );
  }

  @override
  String toString() {
    return (StringBuffer('PendingReadRow(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('seq: $seq, ')
          ..write('args: $args')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(kind, targetId, seq, args);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is PendingReadRow &&
          other.kind == this.kind &&
          other.targetId == this.targetId &&
          other.seq == this.seq &&
          other.args == this.args);
}

class PendingReadsCompanion extends UpdateCompanion<PendingReadRow> {
  final Value<String> kind;
  final Value<String> targetId;
  final Value<int> seq;
  final Value<String?> args;
  final Value<int> rowid;
  const PendingReadsCompanion({
    this.kind = const Value.absent(),
    this.targetId = const Value.absent(),
    this.seq = const Value.absent(),
    this.args = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  PendingReadsCompanion.insert({
    required String kind,
    required String targetId,
    required int seq,
    this.args = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : kind = Value(kind),
       targetId = Value(targetId),
       seq = Value(seq);
  static Insertable<PendingReadRow> custom({
    Expression<String>? kind,
    Expression<String>? targetId,
    Expression<int>? seq,
    Expression<String>? args,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (kind != null) 'kind': kind,
      if (targetId != null) 'target_id': targetId,
      if (seq != null) 'seq': seq,
      if (args != null) 'args': args,
      if (rowid != null) 'rowid': rowid,
    });
  }

  PendingReadsCompanion copyWith({
    Value<String>? kind,
    Value<String>? targetId,
    Value<int>? seq,
    Value<String?>? args,
    Value<int>? rowid,
  }) {
    return PendingReadsCompanion(
      kind: kind ?? this.kind,
      targetId: targetId ?? this.targetId,
      seq: seq ?? this.seq,
      args: args ?? this.args,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (kind.present) {
      map['kind'] = Variable<String>(kind.value);
    }
    if (targetId.present) {
      map['target_id'] = Variable<String>(targetId.value);
    }
    if (seq.present) {
      map['seq'] = Variable<int>(seq.value);
    }
    if (args.present) {
      map['args'] = Variable<String>(args.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('PendingReadsCompanion(')
          ..write('kind: $kind, ')
          ..write('targetId: $targetId, ')
          ..write('seq: $seq, ')
          ..write('args: $args, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$LocalDatabase extends GeneratedDatabase {
  _$LocalDatabase(QueryExecutor e) : super(e);
  late final SearchIndex searchIndex = SearchIndex(this);
  late final $SpacesTable spaces = $SpacesTable(this);
  late final $UserSpaceStatesTable userSpaceStates = $UserSpaceStatesTable(
    this,
  );
  late final $UserChannelStatesTable userChannelStates =
      $UserChannelStatesTable(this);
  late final $ChannelsTable channels = $ChannelsTable(this);
  late final $ChannelOperatorsTable channelOperators = $ChannelOperatorsTable(
    this,
  );
  late final $ForumTagsTable forumTags = $ForumTagsTable(this);
  late final $ThreadsTable threads = $ThreadsTable(this);
  late final $ThreadTagsTable threadTags = $ThreadTagsTable(this);
  late final $MessagesTable messages = $MessagesTable(this);
  late final $ReactionsSummaryTable reactionsSummary = $ReactionsSummaryTable(
    this,
  );
  late final $MyMentionsTable myMentions = $MyMentionsTable(this);
  late final $MessageComponentsTable messageComponents =
      $MessageComponentsTable(this);
  late final $FilesTable files = $FilesTable(this);
  late final $MessageAttachmentsTable messageAttachments =
      $MessageAttachmentsTable(this);
  late final $RunsTable runs = $RunsTable(this);
  late final $RunWakesTable runWakes = $RunWakesTable(this);
  late final $AgentsTable agents = $AgentsTable(this);
  late final $PrincipalsTable principals = $PrincipalsTable(this);
  late final $CommandsTable commands = $CommandsTable(this);
  late final $ReadStatesTable readStates = $ReadStatesTable(this);
  late final $DraftsTable drafts = $DraftsTable(this);
  late final $UserSettingsTable userSettings = $UserSettingsTable(this);
  late final $NotificationPreferencesTable notificationPreferences =
      $NotificationPreferencesTable(this);
  late final $QuietHoursRulesTable quietHoursRules = $QuietHoursRulesTable(
    this,
  );
  late final $InstanceTableTable instanceTable = $InstanceTableTable(this);
  late final $OutboxTable outbox = $OutboxTable(this);
  late final $SyncStateTableTable syncStateTable = $SyncStateTableTable(this);
  late final $LoadedRangesTableTable loadedRangesTable =
      $LoadedRangesTableTable(this);
  late final $FileCacheTable fileCache = $FileCacheTable(this);
  late final $ShareInboxTable shareInbox = $ShareInboxTable(this);
  late final $ForumViewStatesTable forumViewStates = $ForumViewStatesTable(
    this,
  );
  late final $RecentTargetsTable recentTargets = $RecentTargetsTable(this);
  late final $HostKeyPinsTable hostKeyPins = $HostKeyPinsTable(this);
  late final $ChannelViewStatesTable channelViewStates =
      $ChannelViewStatesTable(this);
  late final $ShellViewStatesTable shellViewStates = $ShellViewStatesTable(
    this,
  );
  late final $SpaceViewStatesTable spaceViewStates = $SpaceViewStatesTable(
    this,
  );
  late final $ThreadSeenStatesTable threadSeenStates = $ThreadSeenStatesTable(
    this,
  );
  late final $SearchRowsTable searchRows = $SearchRowsTable(this);
  late final $PendingReadsTable pendingReads = $PendingReadsTable(this);
  late final Index channelsSpace = Index(
    'channels_space',
    'CREATE INDEX channels_space ON channels (space_id)',
  );
  late final Index forumTagsChannel = Index(
    'forum_tags_channel',
    'CREATE INDEX forum_tags_channel ON forum_tags (channel_id)',
  );
  late final Index threadsChannel = Index(
    'threads_channel',
    'CREATE INDEX threads_channel ON threads (channel_id)',
  );
  late final Index threadsLastAccessed = Index(
    'threads_last_accessed',
    'CREATE INDEX threads_last_accessed ON threads (last_accessed_at)',
  );
  late final Index messagesThreadSeq = Index(
    'messages_thread_seq',
    'CREATE INDEX messages_thread_seq ON messages (thread_id, thread_seq)',
  );
  late final Index messagesClientMsg = Index(
    'messages_client_msg',
    'CREATE INDEX messages_client_msg ON messages (client_msg_id)',
  );
  late final Index messagesChannel = Index(
    'messages_channel',
    'CREATE INDEX messages_channel ON messages (channel_id)',
  );
  late final Index myMentionsThread = Index(
    'my_mentions_thread',
    'CREATE INDEX my_mentions_thread ON my_mentions (thread_id)',
  );
  late final Index messageComponentsMessage = Index(
    'message_components_message',
    'CREATE INDEX message_components_message ON message_components (message_id)',
  );
  late final Index filesScopeChannel = Index(
    'files_scope_channel',
    'CREATE INDEX files_scope_channel ON files (scope_channel_id)',
  );
  late final Index messageAttachmentsFile = Index(
    'message_attachments_file',
    'CREATE INDEX message_attachments_file ON message_attachments (file_id)',
  );
  late final Index messageAttachmentsThread = Index(
    'message_attachments_thread',
    'CREATE INDEX message_attachments_thread ON message_attachments (thread_id)',
  );
  late final Index messageAttachmentsChannel = Index(
    'message_attachments_channel',
    'CREATE INDEX message_attachments_channel ON message_attachments (channel_id)',
  );
  late final Index runsThread = Index(
    'runs_thread',
    'CREATE INDEX runs_thread ON runs (thread_id)',
  );
  late final Index runsChannel = Index(
    'runs_channel',
    'CREATE INDEX runs_channel ON runs (channel_id)',
  );
  late final Index runWakesThread = Index(
    'run_wakes_thread',
    'CREATE INDEX run_wakes_thread ON run_wakes (thread_id)',
  );
  late final Index readStatesChannel = Index(
    'read_states_channel',
    'CREATE INDEX read_states_channel ON read_states (channel_id)',
  );
  late final Index draftsChannel = Index(
    'drafts_channel',
    'CREATE INDEX drafts_channel ON drafts (channel_id)',
  );
  late final Index outboxThreadCreated = Index(
    'outbox_thread_created',
    'CREATE INDEX outbox_thread_created ON outbox (thread_id, created_at)',
  );
  late final Index fileCacheLastAccessed = Index(
    'file_cache_last_accessed',
    'CREATE INDEX file_cache_last_accessed ON file_cache (last_accessed_at)',
  );
  late final Index searchRowsTarget = Index(
    'search_rows_target',
    'CREATE INDEX search_rows_target ON search_rows (kind, target_id)',
  );
  late final Index searchRowsThread = Index(
    'search_rows_thread',
    'CREATE INDEX search_rows_thread ON search_rows (thread_id)',
  );
  late final Index searchRowsChannel = Index(
    'search_rows_channel',
    'CREATE INDEX search_rows_channel ON search_rows (channel_id)',
  );
  late final Index searchRowsSpace = Index(
    'search_rows_space',
    'CREATE INDEX search_rows_space ON search_rows (space_id)',
  );
  @override
  Iterable<TableInfo<Table, Object?>> get allTables =>
      allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [
    searchIndex,
    spaces,
    userSpaceStates,
    userChannelStates,
    channels,
    channelOperators,
    forumTags,
    threads,
    threadTags,
    messages,
    reactionsSummary,
    myMentions,
    messageComponents,
    files,
    messageAttachments,
    runs,
    runWakes,
    agents,
    principals,
    commands,
    readStates,
    drafts,
    userSettings,
    notificationPreferences,
    quietHoursRules,
    instanceTable,
    outbox,
    syncStateTable,
    loadedRangesTable,
    fileCache,
    shareInbox,
    forumViewStates,
    recentTargets,
    hostKeyPins,
    channelViewStates,
    shellViewStates,
    spaceViewStates,
    threadSeenStates,
    searchRows,
    pendingReads,
    channelsSpace,
    forumTagsChannel,
    threadsChannel,
    threadsLastAccessed,
    messagesThreadSeq,
    messagesClientMsg,
    messagesChannel,
    myMentionsThread,
    messageComponentsMessage,
    filesScopeChannel,
    messageAttachmentsFile,
    messageAttachmentsThread,
    messageAttachmentsChannel,
    runsThread,
    runsChannel,
    runWakesThread,
    readStatesChannel,
    draftsChannel,
    outboxThreadCreated,
    fileCacheLastAccessed,
    searchRowsTarget,
    searchRowsThread,
    searchRowsChannel,
    searchRowsSpace,
  ];
  @override
  DriftDatabaseOptions get options =>
      const DriftDatabaseOptions(storeDateTimeAsText: true);
}
