// SPDX-License-Identifier: Apache-2.0

/// Opening the encrypted local database (docs/spec/15-client-architecture.md 6.3, R-CL-08,
/// T-DV-01): a 256-bit key from the [DatabaseKeySource] port, SQLite3MultipleCiphers with its
/// default cipher ChaCha20-Poly1305, and the database in its own isolate (15 7.1).
library;

import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/isolate.dart' show DriftRemoteException;
import 'package:drift/native.dart';
import 'package:sqlite3/sqlite3.dart';

import 'database.dart';
import 'models.dart';

/// Length of the database key in bytes (256 bits, 15 6.3).
const int databaseKeyBytes = 32;

/// The cipher SQLite3MultipleCiphers uses by default and the store expects
/// (docs/DECISIONS.md D-M4-12-1).
const String expectedCipher = 'chacha20';

/// Port to the key of the local database. The app creates 32 random bytes at the first start
/// and keeps them in secure storage (M4-18 for desktop, M5 for mobile); this package never
/// stores the key.
abstract interface class DatabaseKeySource {
  /// Returns the 32-byte key of the database. Throws whatever the secure storage throws, and
  /// [LocalStoreKeyError] with [LocalStoreKeyReason.keyMissing] when no key is stored while the
  /// database file exists: a new key never opens that file, so the source never creates one
  /// then (FIX-client-db-key).
  Future<Uint8List> obtainKey();
}

/// Opens the encrypted database [file] with the key of [keys].
///
/// With [inBackground] (the default) the database runs in its own isolate
/// (`NativeDatabase.createInBackground`, 15 7.1); tests may open it in the calling isolate.
/// The first statement on the connection sets the key in the raw form `x'<64 hex>'`, which
/// SQLite3MultipleCiphers takes without a key derivation; then the opener checks that the key
/// opens the file, that the cipher is `chacha20` and that FTS5 is compiled in. The returned
/// database is open and migrated.
///
/// Throws [LocalStoreKeyError] when the key does not open the file (or the key source found no
/// key for an existing file), [LocalStoreUnavailableError] when SQLite cannot read the file at
/// the moment ([openErrorOf]) and [LocalStoreSetupError] when the key does not have 32 bytes or
/// the SQLite library lacks encryption or FTS5. No message contains the key.
///
/// Example: `final db = await openLocalStore(file: File(path), keys: secureKeys);`
Future<LocalDatabase> openLocalStore({
  required File file,
  required DatabaseKeySource keys,
  bool inBackground = true,
  DateTime Function()? clock,
}) async {
  final key = await keys.obtainKey();
  if (key.length != databaseKeyBytes) {
    throw const LocalStoreSetupError('the database key must have 32 bytes');
  }
  // A copy for the setup callback, cleared below once the connection is open; the list of the
  // key source stays with its owner (it may be unmodifiable).
  final keyCopy = Uint8List.fromList(key);
  void setup(Database database) => _setUp(database, keyCopy);
  final QueryExecutor executor = inBackground
      ? NativeDatabase.createInBackground(file, setup: setup)
      : NativeDatabase(file, setup: setup);
  final db = LocalDatabase(executor, file: file, clock: clock);
  try {
    await db.customSelect('SELECT 1').get();
  } on Object catch (error) {
    await db.close();
    final cause = _unwrap(error);
    // An open that fails before the key check (the file cannot be opened at all) is
    // classified the same way.
    if (cause is SqliteException) throw openErrorOf(cause);
    throw cause;
  } finally {
    keyCopy.fillRange(0, keyCopy.length, 0);
  }
  return db;
}

/// Opens an empty in-memory database in the calling isolate for tests, with the same feature
/// checks as [openLocalStore] but without a key; [clock] replaces the time source.
///
/// With [closeStreamsSynchronously] a query stream that loses its last listener stops at once
/// instead of on a timer of the next event loop turn. Tests that share one database across
/// widget tests set it: a timer made in the fake time of a widget test fires only while that
/// test advances it, so it would stay pending when the test ends.
LocalDatabase openInMemoryForTests({
  DateTime Function()? clock,
  bool closeStreamsSynchronously = false,
}) => LocalDatabase(
  DatabaseConnection(
    NativeDatabase.memory(setup: _checkFeatures),
    closeStreamsSynchronously: closeStreamsSynchronously,
  ),
  clock: clock,
);

/// Runs on the database connection before drift uses it.
void _setUp(Database database, Uint8List key) {
  // The hex form exists only in this call (Design note 2): built, used once, not stored.
  final hex = StringBuffer();
  for (final byte in key) {
    hex.write(byte.toRadixString(16).padLeft(2, '0'));
  }
  try {
    database.execute('PRAGMA key = "x\'$hex\'"');
    database.select('SELECT count(*) FROM sqlite_master');
  } on SqliteException catch (error) {
    throw openErrorOf(error);
  }
  final cipher = database.select('PRAGMA cipher');
  if (cipher.isEmpty || cipher.first.values.first != expectedCipher) {
    throw const LocalStoreSetupError(
      'SQLite3MultipleCiphers with the cipher chacha20 is required '
      '(hooks: user_defines: sqlite3: source: sqlite3mc)',
    );
  }
  _checkFeatures(database);
  database.execute('PRAGMA journal_mode = WAL');
}

/// The error of an open that SQLite refused with [error] (FIX-client-db-key): only
/// `SQLITE_NOTADB` and `SQLITE_CORRUPT`, the answers to a key that does not decrypt the file,
/// are a [LocalStoreKeyError]; every other code (busy, locked, I/O, cannot open, permission,
/// the iOS file protection of a locked device) is a [LocalStoreUnavailableError], which the
/// caller retries and never answers with a reset.
Exception openErrorOf(SqliteException error) => switch (error.resultCode) {
  _sqliteNotADb || _sqliteCorrupt => const LocalStoreKeyError(),
  final code => LocalStoreUnavailableError(code),
};

const int _sqliteCorrupt = 11;
const int _sqliteNotADb = 26;

/// Fails when FTS5 is not compiled in (14 6, Design note 5).
void _checkFeatures(Database database) {
  final fts5 = database.select(
    "SELECT sqlite_compileoption_used('ENABLE_FTS5') AS on_",
  );
  if (fts5.first['on_'] != 1) {
    throw const LocalStoreSetupError('the SQLite library lacks FTS5');
  }
}

/// Returns the error of the setup callback that drift wraps when it ran in another isolate.
Object _unwrap(Object error) {
  var current = error;
  while (current is DriftRemoteException) {
    current = current.remoteCause;
  }
  return current;
}
