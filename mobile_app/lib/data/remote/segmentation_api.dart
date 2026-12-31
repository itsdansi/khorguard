import 'dart:io';

import '../../core/config/api_endpoints.dart';
import 'api_client.dart';

/// Batch video segmentation and session history.
///
/// Real-time work goes through [SegmentationSocket] instead.
class SegmentationApi {
  SegmentationApi(this._client);

  final ApiClient _client;

  /// Uploads a whole video. The reply is a zip of the annotated mp4 plus JSON.
  Future<List<int>> segmentVideo(File video) {
    return _client.postFileForBytes(
      ApiEndpoints.segmentVideo,
      file: video,
      field: 'video',
    );
  }

  Future<List<Map<String, dynamic>>> sessions({int limit = 50}) async {
    final dynamic json = await _client.getJson(
      ApiEndpoints.segmentationSessions,
      query: <String, dynamic>{'limit': limit},
    );

    return (json as List<dynamic>).cast<Map<String, dynamic>>();
  }
}
