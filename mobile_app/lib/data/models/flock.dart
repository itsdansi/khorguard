/// A batch of birds in one shed. Detections and health records hang off this.
class Flock {
  const Flock({
    required this.id,
    required this.farmId,
    required this.name,
    this.shedLabel,
    this.breed,
    required this.stage,
    this.placedOn,
    required this.initialCount,
    required this.currentCount,
    required this.mortalityCount,
  });

  final String id;
  final String farmId;
  final String name;
  final String? shedLabel;
  final String? breed;
  final String stage;
  final DateTime? placedOn;
  final int initialCount;
  final int currentCount;
  final int mortalityCount;

  double get mortalityRate =>
      initialCount == 0 ? 0 : mortalityCount / initialCount * 100;

  int? get ageInDays =>
      placedOn == null ? null : DateTime.now().difference(placedOn!).inDays;

  factory Flock.fromJson(Map<String, dynamic> json) {
    return Flock(
      id: json['id'] as String,
      farmId: json['farm_id'] as String? ?? '',
      name: json['name'] as String? ?? '',
      shedLabel: json['shed_label'] as String?,
      breed: json['breed'] as String?,
      stage: json['stage'] as String? ?? 'growing',
      placedOn: json['placed_on'] == null
          ? null
          : DateTime.tryParse(json['placed_on'] as String),
      initialCount: (json['initial_count'] as num?)?.toInt() ?? 0,
      currentCount: (json['current_count'] as num?)?.toInt() ?? 0,
      mortalityCount: (json['mortality_count'] as num?)?.toInt() ?? 0,
    );
  }
}
