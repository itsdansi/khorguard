import 'detection_box.dart';

/// The answer to "is there a chicken in this picture?", plus the evidence.
///
/// Mirrors `DetectionResponse` in `app/detection/schemas.py`.
class DetectionResult {
  const DetectionResult({
    this.id,
    required this.isChicken,
    required this.chickenCount,
    required this.topConfidence,
    required this.boxes,
    required this.imageWidth,
    required this.imageHeight,
    required this.inferenceMs,
    required this.model,
    this.byLabel = const <String, int>{},
    this.deadCount = 0,
    this.createdAt,
  });

  final String? id;
  final bool isChicken;
  final int chickenCount;
  final double topConfidence;
  final List<DetectionBox> boxes;
  final int imageWidth;
  final int imageHeight;
  final double inferenceMs;
  final String model;
  final Map<String, int> byLabel;
  final int deadCount;
  final DateTime? createdAt;

  /// `0.91` -> `91%`
  String get confidenceLabel =>
      '${(topConfidence * 100).toStringAsFixed(0)}%';

  String get verdict => isChicken ? 'Chicken detected' : 'No chicken found';

  factory DetectionResult.fromJson(Map<String, dynamic> json) {
    final Map<String, dynamic> count =
        (json['count'] as Map<String, dynamic>?) ?? <String, dynamic>{};

    return DetectionResult(
      id: json['id'] as String?,
      isChicken: json['is_chicken'] as bool? ?? false,
      chickenCount: (json['chicken_count'] as num?)?.toInt() ?? 0,
      topConfidence: (json['top_confidence'] as num?)?.toDouble() ?? 0.0,
      boxes: ((json['detections'] as List<dynamic>?) ?? <dynamic>[])
          .map((dynamic e) => DetectionBox.fromJson(e as Map<String, dynamic>))
          .toList(),
      imageWidth: (count['image_width'] as num?)?.toInt() ?? 0,
      imageHeight: (count['image_height'] as num?)?.toInt() ?? 0,
      deadCount: (count['dead'] as num?)?.toInt() ?? 0,
      byLabel: ((count['by_label'] as Map<String, dynamic>?) ??
              <String, dynamic>{})
          .map((String k, dynamic v) =>
              MapEntry<String, int>(k, (v as num).toInt())),
      inferenceMs: (json['inference_ms'] as num?)?.toDouble() ?? 0.0,
      model: json['model'] as String? ?? '',
      createdAt: DateTime.now(),
    );
  }
}
