import 'dart:async';

import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';
import 'package:sqflite/sqflite.dart';

/// The on-device database.
///
/// It mirrors the server's tables, minus anything the phone has no use for.
/// Results are written here as soon as they come back, so History works with
/// no signal - which matters on a farm.
///
/// Schema changes go in [_migrate], and [schemaVersion] goes up by one.
class DatabaseHelper {
  DatabaseHelper._();

  static final DatabaseHelper instance = DatabaseHelper._();

  static const String databaseName = 'khorguard.db';
  static const int schemaVersion = 1;

  // Table names.
  static const String tableFlocks = 'flocks';
  static const String tableDetections = 'detections';
  static const String tableSegmentationSessions = 'segmentation_sessions';
  static const String tableHealthRecords = 'health_records';
  static const String tableAlerts = 'alerts';

  Database? _database;

  Future<Database> get database async {
    _database ??= await _open();
    return _database!;
  }

  Future<Database> _open() async {
    final String directory = (await getApplicationDocumentsDirectory()).path;
    final String path = p.join(directory, databaseName);

    return openDatabase(
      path,
      version: schemaVersion,
      onConfigure: (Database db) async {
        await db.execute('PRAGMA foreign_keys = ON');
      },
      onCreate: (Database db, int version) async {
        await _createAll(db);
      },
      onUpgrade: (Database db, int from, int to) async {
        await _migrate(db, from, to);
      },
    );
  }

  Future<void> _createAll(Database db) async {
    await db.execute('''
      CREATE TABLE $tableFlocks (
        id              TEXT PRIMARY KEY,
        farm_id         TEXT,
        name            TEXT NOT NULL,
        shed_label      TEXT,
        breed           TEXT,
        stage           TEXT NOT NULL DEFAULT 'growing',
        placed_on       TEXT,
        initial_count   INTEGER NOT NULL DEFAULT 0,
        current_count   INTEGER NOT NULL DEFAULT 0,
        mortality_count INTEGER NOT NULL DEFAULT 0,
        synced          INTEGER NOT NULL DEFAULT 0
      )
    ''');

    await db.execute('''
      CREATE TABLE $tableDetections (
        id              TEXT PRIMARY KEY,
        remote_id       TEXT,
        flock_id        TEXT,
        is_chicken      INTEGER NOT NULL DEFAULT 0,
        chicken_count   INTEGER NOT NULL DEFAULT 0,
        top_confidence  REAL NOT NULL DEFAULT 0,
        source          TEXT NOT NULL DEFAULT 'camera',
        image_width     INTEGER NOT NULL DEFAULT 0,
        image_height    INTEGER NOT NULL DEFAULT 0,
        boxes_json      TEXT,
        image_path      TEXT,
        inference_ms    REAL NOT NULL DEFAULT 0,
        note            TEXT,
        created_at      TEXT NOT NULL,
        synced          INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (flock_id) REFERENCES $tableFlocks (id) ON DELETE SET NULL
      )
    ''');

    await db.execute('''
      CREATE TABLE $tableSegmentationSessions (
        id                    TEXT PRIMARY KEY,
        remote_id             TEXT,
        flock_id              TEXT,
        source                TEXT NOT NULL DEFAULT 'stream',
        started_at            TEXT,
        ended_at              TEXT,
        total_frames          INTEGER NOT NULL DEFAULT 0,
        total_detections      INTEGER NOT NULL DEFAULT 0,
        avg_objects_per_frame REAL NOT NULL DEFAULT 0,
        peak_objects          INTEGER NOT NULL DEFAULT 0,
        avg_fps               REAL NOT NULL DEFAULT 0,
        created_at            TEXT NOT NULL,
        synced                INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (flock_id) REFERENCES $tableFlocks (id) ON DELETE SET NULL
      )
    ''');

    await db.execute('''
      CREATE TABLE $tableHealthRecords (
        id              TEXT PRIMARY KEY,
        remote_id       TEXT,
        flock_id        TEXT,
        status          TEXT NOT NULL DEFAULT 'unknown',
        score           REAL NOT NULL DEFAULT 0,
        confidence      REAL NOT NULL DEFAULT 0,
        birds_assessed  INTEGER NOT NULL DEFAULT 0,
        healthy_count   INTEGER NOT NULL DEFAULT 0,
        at_risk_count   INTEGER NOT NULL DEFAULT 0,
        sick_count      INTEGER NOT NULL DEFAULT 0,
        indicators_json TEXT,
        model_version   TEXT NOT NULL DEFAULT 'placeholder',
        is_placeholder  INTEGER NOT NULL DEFAULT 1,
        source          TEXT NOT NULL DEFAULT 'camera',
        note            TEXT,
        created_at      TEXT NOT NULL,
        synced          INTEGER NOT NULL DEFAULT 0,
        FOREIGN KEY (flock_id) REFERENCES $tableFlocks (id) ON DELETE CASCADE
      )
    ''');

    await db.execute('''
      CREATE TABLE $tableAlerts (
        id             TEXT PRIMARY KEY,
        flock_id       TEXT,
        severity       TEXT NOT NULL DEFAULT 'info',
        title          TEXT NOT NULL,
        body           TEXT,
        source_feature TEXT NOT NULL DEFAULT 'system',
        is_read        INTEGER NOT NULL DEFAULT 0,
        created_at     TEXT NOT NULL
      )
    ''');

    await db.execute(
      'CREATE INDEX idx_detections_created ON $tableDetections (created_at DESC)',
    );
    await db.execute(
      'CREATE INDEX idx_detections_flock ON $tableDetections (flock_id)',
    );
    await db.execute(
      'CREATE INDEX idx_health_created ON $tableHealthRecords (created_at DESC)',
    );
    await db.execute(
      'CREATE INDEX idx_health_flock ON $tableHealthRecords (flock_id)',
    );
  }

  /// Runs when [schemaVersion] goes up. Add one `if (from < n)` block per
  /// version so an installed app upgrades without losing its history.
  Future<void> _migrate(Database db, int from, int to) async {
    // if (from < 2) {
    //   await db.execute('ALTER TABLE $tableDetections ADD COLUMN weather TEXT');
    // }
  }

  Future<void> close() async {
    await _database?.close();
    _database = null;
  }

  /// Wipes every row but keeps the schema. Used by Settings -> Clear data.
  Future<void> clear() async {
    final Database db = await database;
    final Batch batch = db.batch();
    for (final String table in <String>[
      tableAlerts,
      tableHealthRecords,
      tableSegmentationSessions,
      tableDetections,
      tableFlocks,
    ]) {
      batch.delete(table);
    }
    await batch.commit(noResult: true);
  }
}
