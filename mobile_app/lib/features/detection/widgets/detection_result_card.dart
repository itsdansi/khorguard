import 'package:flutter/material.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/utils/formatters.dart';
import '../../../core/widgets/brand_widgets.dart';
import '../../../data/models/detection_box.dart';
import '../../../data/models/detection_result.dart';

/// The yes/no verdict, with the numbers behind it underneath.
class DetectionResultCard extends StatelessWidget {
  const DetectionResultCard({super.key, required this.result});

  final DetectionResult result;

  @override
  Widget build(BuildContext context) {
    final bool found = result.isChicken;
    final Color accent = found ? AppColors.healthy : AppColors.textSecondary;

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.card,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: accent.withValues(alpha: 0.45)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Container(
                width: 46,
                height: 46,
                decoration: BoxDecoration(
                  color: accent.withValues(alpha: 0.15),
                  shape: BoxShape.circle,
                ),
                child: Icon(
                  found ? Icons.check_rounded : Icons.close_rounded,
                  color: accent,
                  size: 26,
                ),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      found ? 'Yes' : 'No',
                      style: TextStyle(
                        color: accent,
                        fontSize: 26,
                        fontWeight: FontWeight.w800,
                        letterSpacing: -0.8,
                      ),
                    ),
                    Text(
                      result.verdict,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
              if (found)
                StatusPill(
                  label: result.confidenceLabel,
                  color: accent,
                  icon: Icons.bolt_rounded,
                ),
            ],
          ),
          const SizedBox(height: 18),
          const Divider(),
          const SizedBox(height: 14),
          Row(
            children: <Widget>[
              _Metric(label: 'Birds', value: '${result.chickenCount}'),
              _Metric(
                label: 'Objects',
                value: '${result.boxes.length}',
              ),
              _Metric(label: 'Time', value: Fmt.ms(result.inferenceMs)),
            ],
          ),
          if (result.deadCount > 0) ...<Widget>[
            const SizedBox(height: 14),
            StatusPill(
              label: '${result.deadCount} flagged as down',
              color: AppColors.sick,
              icon: Icons.warning_amber_rounded,
            ),
          ],
          if (result.boxes.isNotEmpty) ...<Widget>[
            const SizedBox(height: 18),
            Text('Detections', style: Theme.of(context).textTheme.labelSmall),
            const SizedBox(height: 8),
            ...result.boxes.take(6).map(
                  (DetectionBox box) => Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Row(
                      children: <Widget>[
                        Container(
                          width: 7,
                          height: 7,
                          decoration: BoxDecoration(
                            color: box.isDead
                                ? AppColors.sick
                                : AppColors.brandCyan,
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: Text(
                            box.label.isEmpty ? 'object' : box.label,
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                        ),
                        Text(
                          Fmt.confidence(box.confidence),
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                ),
            if (result.boxes.length > 6)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  '+ ${result.boxes.length - 6} more',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
          ],
        ],
      ),
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Text(label.toUpperCase(),
              style: Theme.of(context).textTheme.labelSmall),
          const SizedBox(height: 4),
          Text(
            value,
            style: const TextStyle(
              color: AppColors.textPrimary,
              fontSize: 18,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}
