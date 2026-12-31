/// One detected object, in absolute pixels of the source image.
class DetectionBox {
  const DetectionBox({
    required this.label,
    required this.confidence,
    required this.x1,
    required this.y1,
    required this.x2,
    required this.y2,
    this.classId = 0,
    this.isChicken = true,
    this.isDead = false,
    this.boxAreaRatio = 0.0,
  });

  final String label;
  final double confidence;
  final double x1;
  final double y1;
  final double x2;
  final double y2;
  final int classId;
  final bool isChicken;
  final bool isDead;
  final double boxAreaRatio;

  double get width => (x2 - x1).abs();
  double get height => (y2 - y1).abs();

  factory DetectionBox.fromJson(Map<String, dynamic> json) {
    final Map<String, dynamic> box =
        (json['box'] as Map<String, dynamic>?) ?? <String, dynamic>{};

    return DetectionBox(
      label: json['label'] as String? ?? json['class_name'] as String? ?? '',
      classId: (json['class_id'] as num?)?.toInt() ?? 0,
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.0,
      x1: (box['x1'] as num?)?.toDouble() ?? 0.0,
      y1: (box['y1'] as num?)?.toDouble() ?? 0.0,
      x2: (box['x2'] as num?)?.toDouble() ?? 0.0,
      y2: (box['y2'] as num?)?.toDouble() ?? 0.0,
      isChicken: json['is_chicken'] as bool? ?? true,
      isDead: json['is_dead'] as bool? ?? false,
      boxAreaRatio: (json['box_area_ratio'] as num?)?.toDouble() ?? 0.0,
    );
  }

  Map<String, dynamic> toJson() => <String, dynamic>{
        'label': label,
        'class_id': classId,
        'confidence': confidence,
        'box': <String, double>{'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2},
        'is_chicken': isChicken,
        'is_dead': isDead,
        'box_area_ratio': boxAreaRatio,
      };
}
