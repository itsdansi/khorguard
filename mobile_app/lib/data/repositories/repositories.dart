import 'dart:io';
import 'dart:typed_data';

import '../local/local_store.dart';
import '../models/alert.dart';
import '../models/detection_result.dart';
import '../models/flock.dart';
import '../models/health_record.dart';
import '../models/segmentation_frame.dart';
import '../remote/api_client.dart';
import '../remote/detection_api.dart';
import '../remote/farm_api.dart';
import '../remote/health_api.dart';
import '../remote/segmentation_api.dart';

/// Repositories sit between the screens and the two data sources.
///
/// The rule throughout: call the API, write the result to the local database,
/// and fall back to the local copy when the network is not there. A farm shed
/// is a bad place to lose your history to a dropped connection.

class DetectionRepository {
  DetectionRepository(this._api, this._store);

  final DetectionApi _api;
  final LocalStore _store;

  Future<DetectionResult> analyze(
    File image, {
    String? flockId,
    String source = 'camera',
  }) async {
    final DetectionResult result = await _api.analyze(
      image,
      flockId: flockId,
      source: source,
    );

    await _store.saveDetection(
      result,
      flockId: flockId,
      source: source,
      imagePath: image.path,
    );

    return result;
  }

  Future<Uint8List> annotated(File image) => _api.annotated(image);

  Future<List<DetectionResult>> history({String? flockId, int limit = 100}) =>
      _store.detections(flockId: flockId, limit: limit);

  Future<int> countToday() => _store.detectionCountToday();
}

class SegmentationRepository {
  SegmentationRepository(this._api, this._store);

  final SegmentationApi _api;
  final LocalStore _store;

  Future<List<int>> segmentVideo(File video) => _api.segmentVideo(video);

  Future<void> saveSession(
    SegmentationSummary summary, {
    String? flockId,
    DateTime? startedAt,
  }) =>
      _store.saveSegmentationSession(
        summary,
        flockId: flockId,
        startedAt: startedAt,
      );

  Future<List<SegmentationSummary>> history({int limit = 50}) =>
      _store.segmentationSessions(limit: limit);
}

class HealthRepository {
  HealthRepository(this._api, this._store);

  final HealthApi _api;
  final LocalStore _store;

  Future<HealthModelStatus> modelStatus() => _api.status();

  Future<HealthRecord> analyze(
    File image, {
    String? flockId,
    int birdCount = 0,
    String source = 'camera',
  }) async {
    final HealthRecord record = await _api.analyze(
      image,
      flockId: flockId,
      birdCount: birdCount,
      source: source,
    );

    await _store.saveHealthRecord(record, flockId: flockId, source: source);
    return record;
  }

  Future<void> cache(HealthRecord record, {String? flockId}) =>
      _store.saveHealthRecord(record, flockId: flockId, source: 'stream');

  Future<List<HealthRecord>> history({String? flockId, int limit = 100}) =>
      _store.healthRecords(flockId: flockId, limit: limit);
}

class FarmRepository {
  FarmRepository(this._api, this._store);

  final FarmApi _api;
  final LocalStore _store;

  /// Flocks from the server when it answers, from the cache when it does not.
  Future<List<Flock>> flocks() async {
    try {
      final List<Flock> remote = await _api.flocks();
      if (remote.isNotEmpty) {
        await _store.upsertFlocks(remote);
      }
      return remote.isEmpty ? await _store.flocks() : remote;
    } on ApiException {
      return _store.flocks();
    }
  }

  Future<List<FarmAlert>> alerts({bool unreadOnly = false}) async {
    try {
      final List<FarmAlert> remote = await _api.alerts(unreadOnly: unreadOnly);
      if (remote.isNotEmpty) {
        await _store.upsertAlerts(remote);
      }
      return remote.isEmpty
          ? await _store.alerts(unreadOnly: unreadOnly)
          : remote;
    } on ApiException {
      return _store.alerts(unreadOnly: unreadOnly);
    }
  }

  Future<void> markRead(String id) => _store.markAlertRead(id);
}

/// One place that wires the clients, APIs and repositories together.
class Services {
  Services._();

  static final Services instance = Services._();

  final ApiClient _client = ApiClient();
  final LocalStore _store = LocalStore.instance;

  late final DetectionRepository detection =
      DetectionRepository(DetectionApi(_client), _store);
  late final SegmentationRepository segmentation =
      SegmentationRepository(SegmentationApi(_client), _store);
  late final HealthRepository health =
      HealthRepository(HealthApi(_client), _store);
  late final FarmRepository farm = FarmRepository(FarmApi(_client), _store);
}
