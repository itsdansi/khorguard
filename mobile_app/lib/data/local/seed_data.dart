import 'package:sqflite/sqflite.dart';

import 'database_helper.dart';

/// Sample rows for the on-device database.
///
/// Runs once, only when the tables are empty, so a fresh install has something
/// to show before the phone has ever reached the API. The numbers follow a
/// mid-size Nepali broiler operation: three sheds, 35-42 day cycles, mortality
/// concentrated in the first week.
///
/// Call it from `main()` after the database opens, or from
/// Settings -> Load sample data.
class SeedData {
  SeedData._();

  static Future<bool> seedIfEmpty() async {
    final Database db = await DatabaseHelper.instance.database;

    final List<Map<String, Object?>> existing = await db.rawQuery(
      'SELECT COUNT(*) AS c FROM ${DatabaseHelper.tableFlocks}',
    );

    if (((existing.first['c'] as int?) ?? 0) > 0) {
      return false;
    }

    await seed(db);
    return true;
  }

  static Future<void> seed(Database db) async {
    final DateTime now = DateTime.now();
    final Batch batch = db.batch();

    // ---- Flocks ----------------------------------------------------------

    const String flockA = 'seed-flock-a';
    const String flockB = 'seed-flock-b';
    const String flockC = 'seed-flock-c';

    batch.insert(DatabaseHelper.tableFlocks, <String, Object?>{
      'id': flockA,
      'farm_id': 'seed-farm',
      'name': 'Batch 2026-11A',
      'shed_label': 'Shed 1',
      'breed': 'Cobb 500',
      'stage': 'finishing',
      'placed_on': now.subtract(const Duration(days: 33)).toIso8601String(),
      'initial_count': 2000,
      'current_count': 1918,
      'mortality_count': 82,
      'synced': 0,
    });

    batch.insert(DatabaseHelper.tableFlocks, <String, Object?>{
      'id': flockB,
      'farm_id': 'seed-farm',
      'name': 'Batch 2026-12B',
      'shed_label': 'Shed 2',
      'breed': 'Ross 308',
      'stage': 'growing',
      'placed_on': now.subtract(const Duration(days: 18)).toIso8601String(),
      'initial_count': 1500,
      'current_count': 1461,
      'mortality_count': 39,
      'synced': 0,
    });

    batch.insert(DatabaseHelper.tableFlocks, <String, Object?>{
      'id': flockC,
      'farm_id': 'seed-farm',
      'name': 'Batch 2026-12C',
      'shed_label': 'Shed 3',
      'breed': 'Cobb 500',
      'stage': 'brooding',
      'placed_on': now.subtract(const Duration(days: 5)).toIso8601String(),
      'initial_count': 1800,
      'current_count': 1772,
      'mortality_count': 28,
      'synced': 0,
    });

    // ---- Detections ------------------------------------------------------

    const List<String> flockCycle = <String>[flockA, flockB, flockC];

    for (int i = 0; i < 18; i++) {
      final bool found = i % 7 != 0;
      final int count = found ? 5 + (i * 3) % 24 : 0;

      batch.insert(DatabaseHelper.tableDetections, <String, Object?>{
        'id': 'seed-det-$i',
        'flock_id': flockCycle[i % 3],
        'is_chicken': found ? 1 : 0,
        'chicken_count': count,
        'top_confidence': found ? 0.74 + (i % 20) / 100 : 0.0,
        'source': i % 3 == 0 ? 'gallery' : 'camera',
        'image_width': 1280,
        'image_height': 720,
        'boxes_json': found
            ? '[{"label":"chicken","class_id":0,"confidence":0.9,'
                '"box":{"x1":120,"y1":80,"x2":540,"y2":470},'
                '"is_chicken":true,"is_dead":false,"box_area_ratio":0.18}]'
            : '[]',
        'inference_ms': 48.0 + (i % 12) * 11,
        'created_at':
            now.subtract(Duration(hours: i * 7)).toIso8601String(),
        'synced': 0,
      });
    }

    // ---- Segmentation sessions -------------------------------------------

    const List<List<num>> sessions = <List<num>>[
      <num>[1, 860, 14, 12.4],
      <num>[3, 1240, 19, 10.8],
      <num>[6, 540, 11, 13.9],
    ];

    for (int i = 0; i < sessions.length; i++) {
      final List<num> s = sessions[i];
      final DateTime ended = now.subtract(Duration(days: s[0].toInt()));

      batch.insert(DatabaseHelper.tableSegmentationSessions, <String, Object?>{
        'id': 'seed-seg-$i',
        'flock_id': flockCycle[i % 3],
        'source': 'stream',
        'started_at':
            ended.subtract(const Duration(minutes: 12)).toIso8601String(),
        'ended_at': ended.toIso8601String(),
        'total_frames': s[1].toInt(),
        'total_detections': s[1].toInt() * s[2].toInt(),
        'avg_objects_per_frame': s[2].toDouble(),
        'peak_objects': s[2].toInt() + 5,
        'avg_fps': s[3].toDouble(),
        'created_at': ended.toIso8601String(),
        'synced': 0,
      });
    }

    // ---- Health records --------------------------------------------------

    const List<double> scores = <double>[
      88.4, 72.1, 91.2, 64.8, 83.0, 76.5, 58.9, 94.1, 69.3, 81.7, 86.2, 61.4,
    ];

    for (int i = 0; i < scores.length; i++) {
      final double score = scores[i];
      final String status =
          score >= 80 ? 'healthy' : (score >= 65 ? 'at_risk' : 'sick');
      final int assessed = 8 + (i * 2) % 22;
      final int sick = ((assessed * (1 - score / 100)) * 0.6).round();
      final int atRisk = ((assessed * (1 - score / 100)) * 0.4).round();

      batch.insert(DatabaseHelper.tableHealthRecords, <String, Object?>{
        'id': 'seed-health-$i',
        'flock_id': flockCycle[i % 3],
        'status': status,
        'score': score,
        'confidence': 0.6 + (i % 30) / 100,
        'birds_assessed': assessed,
        'healthy_count': (assessed - sick - atRisk).clamp(0, assessed),
        'at_risk_count': atRisk,
        'sick_count': sick,
        'indicators_json': '{"posture":0.86,"plumage":0.79,"activity":0.74,'
            '"comb_colour":0.9,"crowding":0.68}',
        'model_version': 'placeholder-0.1',
        'is_placeholder': 1,
        'source': 'camera',
        'note': 'Sample row. Replace once the trained health model is in place.',
        'created_at':
            now.subtract(Duration(hours: i * 11)).toIso8601String(),
        'synced': 0,
      });
    }

    // ---- Alerts ----------------------------------------------------------

    batch.insert(DatabaseHelper.tableAlerts, <String, Object?>{
      'id': 'seed-alert-1',
      'flock_id': flockA,
      'severity': 'warning',
      'title': 'Mortality above target',
      'body':
          'Shed 1 is at 4.1% cumulative mortality on day 33, against a 3.5% target.',
      'source_feature': 'health',
      'is_read': 0,
      'created_at': now.subtract(const Duration(hours: 3)).toIso8601String(),
    });

    batch.insert(DatabaseHelper.tableAlerts, <String, Object?>{
      'id': 'seed-alert-2',
      'flock_id': flockC,
      'severity': 'critical',
      'title': 'Crowding detected in Shed 3',
      'body':
          'Live segmentation counted 24 birds per frame near the feeder for 6 minutes.',
      'source_feature': 'segmentation',
      'is_read': 0,
      'created_at': now.subtract(const Duration(hours: 9)).toIso8601String(),
    });

    batch.insert(DatabaseHelper.tableAlerts, <String, Object?>{
      'id': 'seed-alert-3',
      'flock_id': flockB,
      'severity': 'info',
      'title': 'Vaccination due',
      'body': 'Gumboro booster is due for Batch 2026-12B tomorrow.',
      'source_feature': 'system',
      'is_read': 1,
      'created_at': now.subtract(const Duration(days: 1)).toIso8601String(),
    });

    await batch.commit(noResult: true);
  }
}
