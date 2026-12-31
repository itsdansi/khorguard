import 'dart:io';
import 'dart:typed_data';

import '../../core/config/api_endpoints.dart';
import '../models/detection_result.dart';
import 'api_client.dart';

/// Still-image chicken detection.
class DetectionApi {
  DetectionApi(this._client);

  final ApiClient _client;

  /// The yes/no call. Returns structured JSON rather than a drawn image.
  Future<DetectionResult> analyze(
    File image, {
    String? flockId,
    String source = 'camera',
    bool save = true,
  }) async {
    final dynamic json = await _client.postFile(
      ApiEndpoints.detectAnalyze,
      file: image,
      field: 'image',
      fields: <String, String>{
        if (flockId != null) 'flock_id': flockId,
        'source': source,
        'save': save.toString(),
      },
    );

    return DetectionResult.fromJson(json as Map<String, dynamic>);
  }

  /// The same picture with boxes drawn on it, as JPEG bytes.
  Future<Uint8List> annotated(File image) async {
    final List<int> bytes = await _client.postFileForBytes(
      ApiEndpoints.detectAnnotated,
      file: image,
      field: 'image',
    );

    return Uint8List.fromList(bytes);
  }

  /// Server-side detection history.
  Future<List<Map<String, dynamic>>> records({
    String? flockId,
    int limit = 50,
  }) async {
    final dynamic json = await _client.getJson(
      ApiEndpoints.detectionRecords,
      query: <String, dynamic>{
        if (flockId != null) 'flock_id': flockId,
        'limit': limit,
      },
    );

    return (json as List<dynamic>).cast<Map<String, dynamic>>();
  }
}
