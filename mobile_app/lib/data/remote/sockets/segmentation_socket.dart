import 'dart:async';
import 'dart:typed_data';

import '../../../core/config/api_endpoints.dart';
import '../../models/segmentation_frame.dart';
import 'frame_socket.dart';

/// Real-time segmentation over `/segmentation/stream`.
///
/// The server sends two messages per frame - JSON first, then the annotated
/// JPEG. This class holds the JSON until its image arrives and emits the pair
/// as one [SegmentationFrame], so the UI never shows numbers from one frame
/// over the picture from another.
class SegmentationSocket extends FrameSocket {
  SegmentationSocket() : super(ApiEndpoints.segmentationSocket);

  final StreamController<SegmentationFrame> _frames =
      StreamController<SegmentationFrame>.broadcast();
  final StreamController<SegmentationSummary> _summaries =
      StreamController<SegmentationSummary>.broadcast();

  Stream<SegmentationFrame> get frames => _frames.stream;
  Stream<SegmentationSummary> get summaries => _summaries.stream;

  SegmentationFrame? _pending;

  @override
  void handleText(Map<String, dynamic> json) {
    final Object? type = json['type'];

    if (type == 'frame') {
      _pending = SegmentationFrame.fromJson(json);
    } else if (type == 'summary' && !_summaries.isClosed) {
      _summaries.add(SegmentationSummary.fromJson(json));
    }
    // 'ready' needs no handling; anything else is ignored.
  }

  @override
  void handleBinary(Uint8List bytes) {
    final SegmentationFrame? pending = _pending;

    if (pending == null) {
      return;
    }

    _pending = null;

    if (!_frames.isClosed) {
      _frames.add(pending.withImage(bytes));
    }
  }

  @override
  Future<void> dispose() async {
    await super.dispose();
    await _frames.close();
    await _summaries.close();
  }
}
