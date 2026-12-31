/// Something the farmer should look at.
class FarmAlert {
  const FarmAlert({
    required this.id,
    required this.severity,
    required this.title,
    this.body,
    this.flockId,
    this.sourceFeature = 'system',
    this.isRead = false,
  });

  final String id;

  /// `info` | `warning` | `critical`
  final String severity;
  final String title;
  final String? body;
  final String? flockId;
  final String sourceFeature;
  final bool isRead;

  factory FarmAlert.fromJson(Map<String, dynamic> json) {
    return FarmAlert(
      id: json['id'] as String,
      severity: json['severity'] as String? ?? 'info',
      title: json['title'] as String? ?? '',
      body: json['body'] as String?,
      flockId: json['flock_id'] as String?,
      sourceFeature: json['source_feature'] as String? ?? 'system',
      isRead: json['is_read'] as bool? ?? false,
    );
  }
}
