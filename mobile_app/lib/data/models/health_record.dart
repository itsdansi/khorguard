/// One health assessment, from the API or the local cache.
///
/// Mirrors `HealthAnalysisResponse` in `app/health/schemas.py`.
class HealthRecord {
  const HealthRecord({
    this.id,
    required this.status,
    required this.score,
    required this.confidence,
    required this.birdsAssessed,
    required this.healthyCount,
    required this.atRiskCount,
    required this.sickCount,
    this.indicators = const <String, double>{},
    this.modelVersion = 'placeholder',
    this.isPlaceholder = true,
    this.inferenceMs = 0.0,
    this.note,
    this.flockId,
    this.createdAt,
  });

  final String? id;

  /// `healthy` | `at_risk` | `sick` | `unknown`
  final String status;

  /// 0-100.
  final double score;
  final double confidence;

  final int birdsAssessed;
  final int healthyCount;
  final int atRiskCount;
  final int sickCount;

  /// Per-signal scores: posture, plumage, activity, comb_colour, crowding.
  final Map<String, double> indicators;

  final String modelVersion;

  /// True while no trained health model is loaded on the server.
  final bool isPlaceholder;

  final double inferenceMs;
  final String? note;
  final String? flockId;
  final DateTime? createdAt;

  String get statusLabel {
    switch (status) {
      case 'healthy':
        return 'Healthy';
      case 'at_risk':
        return 'At risk';
      case 'sick':
        return 'Sick';
      default:
        return 'Unknown';
    }
  }

  factory HealthRecord.fromJson(Map<String, dynamic> json) {
    return HealthRecord(
      id: json['id'] as String?,
      status: json['status'] as String? ?? 'unknown',
      score: (json['score'] as num?)?.toDouble() ?? 0.0,
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.0,
      birdsAssessed: (json['birds_assessed'] as num?)?.toInt() ?? 0,
      healthyCount: (json['healthy_count'] as num?)?.toInt() ?? 0,
      atRiskCount: (json['at_risk_count'] as num?)?.toInt() ?? 0,
      sickCount: (json['sick_count'] as num?)?.toInt() ?? 0,
      indicators: ((json['indicators'] as Map<String, dynamic>?) ??
              <String, dynamic>{})
          .map((String k, dynamic v) =>
              MapEntry<String, double>(k, (v as num).toDouble())),
      modelVersion: json['model_version'] as String? ?? 'placeholder',
      isPlaceholder: json['is_placeholder'] as bool? ?? true,
      inferenceMs: (json['inference_ms'] as num?)?.toDouble() ?? 0.0,
      note: json['note'] as String?,
      flockId: json['flock_id'] as String?,
      createdAt: DateTime.now(),
    );
  }
}

/// Whether the server is running the real model or the stand-in.
class HealthModelStatus {
  const HealthModelStatus({
    required this.isPlaceholder,
    required this.modelVersion,
    required this.modelPath,
    this.expectedClasses = const <String>[],
  });

  final bool isPlaceholder;
  final String modelVersion;
  final String modelPath;
  final List<String> expectedClasses;

  factory HealthModelStatus.fromJson(Map<String, dynamic> json) {
    return HealthModelStatus(
      isPlaceholder: json['is_placeholder'] as bool? ?? true,
      modelVersion: json['model_version'] as String? ?? 'placeholder',
      modelPath: json['model_path'] as String? ?? '',
      expectedClasses:
          ((json['expected_classes'] as List<dynamic>?) ?? <dynamic>[])
              .map((dynamic e) => e.toString())
              .toList(),
    );
  }
}
