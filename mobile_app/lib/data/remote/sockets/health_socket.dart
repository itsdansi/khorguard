import 'dart:async';
import 'dart:typed_data';

import '../../../core/config/api_endpoints.dart';
import '../../models/health_record.dart';
import 'frame_socket.dart';

/// Continuous health assessment over `/health-analysis/stream`.
///
/// Unlike the segmentation socket this one replies with text only - there is
/// no annotated frame to send back - so [markReplyReceived] is called from
/// [handleText] to release the next frame.
class HealthSocket extends FrameSocket {
  HealthSocket() : super(ApiEndpoints.healthSocket);

  final StreamController<HealthRecord> _assessments =
      StreamController<HealthRecord>.broadcast();
  final StreamController<Map<String, dynamic>> _summaries =
      StreamController<Map<String, dynamic>>.broadcast();

  Stream<HealthRecord> get assessments => _assessments.stream;
  Stream<Map<String, dynamic>> get summaries => _summaries.stream;

  bool isPlaceholder = true;
  String modelVersion = 'placeholder';

  @override
  void handleText(Map<String, dynamic> json) {
    final Object? type = json['type'];

    if (type == 'ready') {
      isPlaceholder = json['is_placeholder'] as bool? ?? true;
      modelVersion = json['model_version'] as String? ?? 'placeholder';
    } else if (type == 'health') {
      markReplyReceived();
      if (!_assessments.isClosed) {
        _assessments.add(HealthRecord.fromJson(json));
      }
    } else if (type == 'summary' && !_summaries.isClosed) {
      _summaries.add(json);
    }
  }

  @override
  void handleBinary(Uint8List bytes) {
    // The health stream does not send frames back.
  }

  @override
  Future<void> dispose() async {
    await super.dispose();
    await _assessments.close();
    await _summaries.close();
  }
}
