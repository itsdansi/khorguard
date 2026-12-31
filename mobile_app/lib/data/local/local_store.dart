import 'dart:convert';
import 'dart:math';

import 'package:sqflite/sqflite.dart';

import '../models/alert.dart';
import '../models/detection_box.dart';
import '../models/detection_result.dart';
import '../models/flock.dart';
import '../models/health_record.dart';
import '../models/segmentation_frame.dart';
import 'database_helper.dart';

String _id() {
  final Random random = Random.secure();
  return List<int>.generate(16, (_) => random.nextInt(256))
      .map((int b) => b.toRadixString(16).padLeft(2, '0'))
      .join();
}

/// Reads and writes for the on-device tables.
///
/// One class rather than a DAO per table: the app has five small tables and
/// splitting them up would cost more in navigation than it saves.
class LocalStore {
  LocalStore._();

  static final LocalStore instance = LocalStore._();

  Future<Database> get _db async => DatabaseHelper.instance.database;

  // ---- Flocks ------------------------------------------------------------

  Future<void> upsertFlocks(List<Flock> flocks) async {
    final Database db = await _db;
    final Batch batch = db.batch();

    for (final Flock flock in flocks) {
      batch.insert(
        DatabaseHelper.tableFlocks,
        <String, Object?>{
          'id': flock.id,
          'farm_id': flock.farmId,
          'name': flock.name,
          'shed_label': flock.shedLabel,
          'breed': flock.breed,
          'stage': flock.stage,
          'placed_on': flock.placedOn?.toIso8601String(),
          'initial_count': flock.initialCount,
          'current_count': flock.currentCount,
          'mortality_count': flock.mortalityCount,
          'synced': 1,
        },
        conflictAlgorithm: ConflictAlgorithm.replace,
      );
    }

    await batch.commit(noResult: true);
  }

  Future<List<Flock>> flocks() async {
    final Database db = await _db;
    final List<Map<String, Object?>> rows =
        await db.query(DatabaseHelper.tableFlocks, orderBy: 'name ASC');

    return rows
        .map((Map<String, Object?> r) => Flock(
              id: r['id']! as String,
              farmId: (r['farm_id'] as String?) ?? '',
              name: r['name']! as String,
              shedLabel: r['shed_label'] as String?,
              breed: r['breed'] as String?,
              stage: (r['stage'] as String?) ?? 'growing',
              placedOn: r['placed_on'] == null
                  ? null
                  : DateTime.tryParse(r['placed_on']! as String),
              initialCount: (r['initial_count'] as int?) ?? 0,
              currentCount: (r['current_count'] as int?) ?? 0,
              mortalityCount: (r['mortality_count'] as int?) ?? 0,
            ))
        .toList();
  }

  // ---- Detections --------------------------------------------------------

  Future<String> saveDetection(
    DetectionResult result, {
    String? flockId,
    String source = 'camera',
    String? imagePath,
    String? note,
  }) async {
    final Database db = await _db;
    final String id = _id();

    await db.insert(DatabaseHelper.tableDetections, <String, Object?>{
      'id': id,
      'remote_id': result.id,
      'flock_id': flockId,
      'is_chicken': result.isChicken ? 1 : 0,
      'chicken_count': result.chickenCount,
      'top_confidence': result.topConfidence,
      'source': source,
      'image_width': result.imageWidth,
      'image_height': result.imageHeight,
      'boxes_json': jsonEncode(
        result.boxes.map((DetectionBox b) => b.toJson()).toList(),
      ),
      'image_path': imagePath,
      'inference_ms': result.inferenceMs,
      'note': note,
      'created_at': DateTime.now().toIso8601String(),
      'synced': result.id == null ? 0 : 1,
    });

    return id;
  }

  Future<List<DetectionResult>> detections({String? flockId, int limit = 100}) async {
    final Database db = await _db;

    final List<Map<String, Object?>> rows = await db.query(
      DatabaseHelper.tableDetections,
      where: flockId == null ? null : 'flock_id = ?',
      whereArgs: flockId == null ? null : <Object?>[flockId],
      orderBy: 'created_at DESC',
      limit: limit,
    );

    return rows.map((Map<String, Object?> r) {
      final List<dynamic> boxes =
          jsonDecode((r['boxes_json'] as String?) ?? '[]') as List<dynamic>;

      return DetectionResult(
        id: r['remote_id'] as String?,
        isChicken: (r['is_chicken'] as int?) == 1,
        chickenCount: (r['chicken_count'] as int?) ?? 0,
        topConfidence: (r['top_confidence'] as num?)?.toDouble() ?? 0.0,
        boxes: boxes
            .map((dynamic e) =>
                DetectionBox.fromJson(e as Map<String, dynamic>))
            .toList(),
        imageWidth: (r['image_width'] as int?) ?? 0,
        imageHeight: (r['image_height'] as int?) ?? 0,
        inferenceMs: (r['inference_ms'] as num?)?.toDouble() ?? 0.0,
        model: '',
        createdAt: DateTime.tryParse((r['created_at'] as String?) ?? ''),
      );
    }).toList();
  }

  Future<int> detectionCountToday() async {
    final Database db = await _db;
    final DateTime start = DateTime.now();
    final String midnight =
        DateTime(start.year, start.month, start.day).toIso8601String();

    final List<Map<String, Object?>> rows = await db.rawQuery(
      'SELECT COUNT(*) AS c FROM ${DatabaseHelper.tableDetections} WHERE created_at >= ?',
      <Object?>[midnight],
    );

    return (rows.first['c'] as int?) ?? 0;
  }

  // ---- Segmentation sessions ---------------------------------------------

  Future<String> saveSegmentationSession(
    SegmentationSummary summary, {
    String? flockId,
    DateTime? startedAt,
  }) async {
    final Database db = await _db;
    final String id = _id();
    final DateTime now = DateTime.now();

    await db.insert(DatabaseHelper.tableSegmentationSessions, <String, Object?>{
      'id': id,
      'remote_id': summary.sessionId,
      'flock_id': flockId,
      'source': 'stream',
      'started_at': (startedAt ?? now).toIso8601String(),
      'ended_at': now.toIso8601String(),
      'total_frames': summary.totalFrames,
      'total_detections': summary.totalDetections,
      'avg_objects_per_frame': summary.avgObjectsPerFrame,
      'peak_objects': summary.peakObjects,
      'avg_fps': summary.avgFps,
      'created_at': now.toIso8601String(),
      'synced': summary.sessionId == null ? 0 : 1,
    });

    return id;
  }

  Future<List<SegmentationSummary>> segmentationSessions({int limit = 50}) async {
    final Database db = await _db;

    final List<Map<String, Object?>> rows = await db.query(
      DatabaseHelper.tableSegmentationSessions,
      orderBy: 'created_at DESC',
      limit: limit,
    );

    return rows
        .map((Map<String, Object?> r) => SegmentationSummary(
              sessionId: r['remote_id'] as String?,
              totalFrames: (r['total_frames'] as int?) ?? 0,
              totalDetections: (r['total_detections'] as int?) ?? 0,
              avgObjectsPerFrame:
                  (r['avg_objects_per_frame'] as num?)?.toDouble() ?? 0.0,
              peakObjects: (r['peak_objects'] as int?) ?? 0,
              avgFps: (r['avg_fps'] as num?)?.toDouble() ?? 0.0,
            ))
        .toList();
  }

  // ---- Health ------------------------------------------------------------

  Future<String> saveHealthRecord(
    HealthRecord record, {
    String? flockId,
    String source = 'camera',
  }) async {
    final Database db = await _db;
    final String id = _id();

    await db.insert(DatabaseHelper.tableHealthRecords, <String, Object?>{
      'id': id,
      'remote_id': record.id,
      'flock_id': flockId ?? record.flockId,
      'status': record.status,
      'score': record.score,
      'confidence': record.confidence,
      'birds_assessed': record.birdsAssessed,
      'healthy_count': record.healthyCount,
      'at_risk_count': record.atRiskCount,
      'sick_count': record.sickCount,
      'indicators_json': jsonEncode(record.indicators),
      'model_version': record.modelVersion,
      'is_placeholder': record.isPlaceholder ? 1 : 0,
      'source': source,
      'note': record.note,
      'created_at': DateTime.now().toIso8601String(),
      'synced': record.id == null ? 0 : 1,
    });

    return id;
  }

  Future<List<HealthRecord>> healthRecords({String? flockId, int limit = 100}) async {
    final Database db = await _db;

    final List<Map<String, Object?>> rows = await db.query(
      DatabaseHelper.tableHealthRecords,
      where: flockId == null ? null : 'flock_id = ?',
      whereArgs: flockId == null ? null : <Object?>[flockId],
      orderBy: 'created_at DESC',
      limit: limit,
    );

    return rows.map((Map<String, Object?> r) {
      final Map<String, dynamic> indicators = jsonDecode(
        (r['indicators_json'] as String?) ?? '{}',
      ) as Map<String, dynamic>;

      return HealthRecord(
        id: r['remote_id'] as String?,
        status: (r['status'] as String?) ?? 'unknown',
        score: (r['score'] as num?)?.toDouble() ?? 0.0,
        confidence: (r['confidence'] as num?)?.toDouble() ?? 0.0,
        birdsAssessed: (r['birds_assessed'] as int?) ?? 0,
        healthyCount: (r['healthy_count'] as int?) ?? 0,
        atRiskCount: (r['at_risk_count'] as int?) ?? 0,
        sickCount: (r['sick_count'] as int?) ?? 0,
        indicators: indicators.map((String k, dynamic v) =>
            MapEntry<String, double>(k, (v as num).toDouble())),
        modelVersion: (r['model_version'] as String?) ?? 'placeholder',
        isPlaceholder: (r['is_placeholder'] as int?) == 1,
        note: r['note'] as String?,
        flockId: r['flock_id'] as String?,
        createdAt: DateTime.tryParse((r['created_at'] as String?) ?? ''),
      );
    }).toList();
  }

  // ---- Alerts ------------------------------------------------------------

  Future<void> upsertAlerts(List<FarmAlert> alerts) async {
    final Database db = await _db;
    final Batch batch = db.batch();

    for (final FarmAlert alert in alerts) {
      batch.insert(
        DatabaseHelper.tableAlerts,
        <String, Object?>{
          'id': alert.id,
          'flock_id': alert.flockId,
          'severity': alert.severity,
          'title': alert.title,
          'body': alert.body,
          'source_feature': alert.sourceFeature,
          'is_read': alert.isRead ? 1 : 0,
          'created_at': DateTime.now().toIso8601String(),
        },
        conflictAlgorithm: ConflictAlgorithm.replace,
      );
    }

    await batch.commit(noResult: true);
  }

  Future<List<FarmAlert>> alerts({bool unreadOnly = false, int limit = 50}) async {
    final Database db = await _db;

    final List<Map<String, Object?>> rows = await db.query(
      DatabaseHelper.tableAlerts,
      where: unreadOnly ? 'is_read = 0' : null,
      orderBy: 'created_at DESC',
      limit: limit,
    );

    return rows
        .map((Map<String, Object?> r) => FarmAlert(
              id: r['id']! as String,
              severity: (r['severity'] as String?) ?? 'info',
              title: (r['title'] as String?) ?? '',
              body: r['body'] as String?,
              flockId: r['flock_id'] as String?,
              sourceFeature: (r['source_feature'] as String?) ?? 'system',
              isRead: (r['is_read'] as int?) == 1,
            ))
        .toList();
  }

  Future<void> markAlertRead(String id) async {
    final Database db = await _db;
    await db.update(
      DatabaseHelper.tableAlerts,
      <String, Object?>{'is_read': 1},
      where: 'id = ?',
      whereArgs: <Object?>[id],
    );
  }
}
