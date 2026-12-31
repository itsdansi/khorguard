import 'dart:io';

import '../../core/config/api_endpoints.dart';
import '../models/health_record.dart';
import 'api_client.dart';

/// Flock health analysis.
///
/// The server runs a placeholder until the trained weights are dropped in, so
/// always check [status] before presenting a result as authoritative.
class HealthApi {
  HealthApi(this._client);

  final ApiClient _client;

  Future<HealthModelStatus> status() async {
    final dynamic json = await _client.getJson(ApiEndpoints.healthStatus);
    return HealthModelStatus.fromJson(json as Map<String, dynamic>);
  }

  Future<HealthRecord> analyze(
    File image, {
    String? flockId,
    int birdCount = 0,
    String source = 'camera',
    bool save = true,
  }) async {
    final dynamic json = await _client.postFile(
      ApiEndpoints.healthImage,
      file: image,
      field: 'image',
      fields: <String, String>{
        if (flockId != null) 'flock_id': flockId,
        'bird_count': birdCount.toString(),
        'source': source,
        'save': save.toString(),
      },
    );

    return HealthRecord.fromJson(json as Map<String, dynamic>);
  }

  Future<List<HealthRecord>> records({String? flockId, int limit = 50}) async {
    final dynamic json = await _client.getJson(
      ApiEndpoints.healthRecords,
      query: <String, dynamic>{
        if (flockId != null) 'flock_id': flockId,
        'limit': limit,
      },
    );

    return (json as List<dynamic>)
        .map((dynamic e) => HealthRecord.fromJson(e as Map<String, dynamic>))
        .toList();
  }
}
