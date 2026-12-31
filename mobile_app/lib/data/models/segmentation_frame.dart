import 'dart:typed_data';

import 'detection_box.dart';

/// One processed frame from the `/segmentation/stream` socket.
///
/// The server sends two messages per frame: this JSON, then the annotated
/// JPEG. [SegmentationFrame] pairs them back up.
class SegmentationFrame {
  const SegmentationFrame({
    required this.frame,
    required this.detectionCount,
    required this.objects,
    required this.inferenceMs,
    required this.fps,
    this.image,
  });

  final int frame;
  final int detectionCount;
  final List<DetectionBox> objects;
  final double inferenceMs;
  final double fps;

  /// The annotated JPEG. Null until the binary half of the pair arrives.
  final Uint8List? image;

  SegmentationFrame withImage(Uint8List bytes) => SegmentationFrame(
        frame: frame,
        detectionCount: detectionCount,
        objects: objects,
        inferenceMs: inferenceMs,
        fps: fps,
        image: bytes,
      );

  factory SegmentationFrame.fromJson(Map<String, dynamic> json) {
    return SegmentationFrame(
      frame: (json['frame'] as num?)?.toInt() ?? 0,
      detectionCount: (json['detection_count'] as num?)?.toInt() ?? 0,
      objects: ((json['detections'] as List<dynamic>?) ?? <dynamic>[])
          .map((dynamic e) => DetectionBox.fromJson(e as Map<String, dynamic>))
          .toList(),
      inferenceMs: (json['inference_ms'] as num?)?.toDouble() ?? 0.0,
      fps: (json['fps'] as num?)?.toDouble() ?? 0.0,
    );
  }
}

/// The closing message of a stream session.
class SegmentationSummary {
  const SegmentationSummary({
    this.sessionId,
    required this.totalFrames,
    required this.totalDetections,
    required this.avgObjectsPerFrame,
    required this.peakObjects,
    required this.avgFps,
  });

  final String? sessionId;
  final int totalFrames;
  final int totalDetections;
  final double avgObjectsPerFrame;
  final int peakObjects;
  final double avgFps;

  factory SegmentationSummary.fromJson(Map<String, dynamic> json) {
    return SegmentationSummary(
      sessionId: json['session_id'] as String?,
      totalFrames: (json['total_frames'] as num?)?.toInt() ?? 0,
      totalDetections: (json['total_detections'] as num?)?.toInt() ?? 0,
      avgObjectsPerFrame:
          (json['avg_objects_per_frame'] as num?)?.toDouble() ?? 0.0,
      peakObjects: (json['peak_objects'] as num?)?.toInt() ?? 0,
      avgFps: (json['avg_fps'] as num?)?.toDouble() ?? 0.0,
    );
  }
}
