import 'package:flutter/material.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/theme/app_theme.dart';

/// The strip of live numbers under the segmentation viewport.
class LiveStatsBar extends StatelessWidget {
  const LiveStatsBar({
    super.key,
    required this.objects,
    required this.fps,
    required this.inferenceMs,
    required this.frames,
  });

  final int objects;
  final double fps;
  final double inferenceMs;
  final int frames;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 14),
      decoration: BoxDecoration(
        color: AppColors.card,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        children: <Widget>[
          _Cell(
            label: 'In frame',
            value: '$objects',
            accent: AppColors.brandMint,
          ),
          const _Divider(),
          _Cell(label: 'FPS', value: fps.toStringAsFixed(1)),
          const _Divider(),
          _Cell(label: 'Latency', value: '${inferenceMs.toStringAsFixed(0)}ms'),
          const _Divider(),
          _Cell(label: 'Frames', value: '$frames'),
        ],
      ),
    );
  }
}

class _Cell extends StatelessWidget {
  const _Cell({required this.label, required this.value, this.accent});

  final String label;
  final String value;
  final Color? accent;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        children: <Widget>[
          Text(
            value,
            style: TextStyle(
              color: accent ?? AppColors.textPrimary,
              fontSize: 19,
              fontWeight: FontWeight.w800,
              letterSpacing: -0.4,
            ),
          ),
          const SizedBox(height: 3),
          Text(
            label.toUpperCase(),
            style: Theme.of(context).textTheme.labelSmall,
          ),
        ],
      ),
    );
  }
}

class _Divider extends StatelessWidget {
  const _Divider();

  @override
  Widget build(BuildContext context) =>
      Container(width: 1, height: 28, color: AppColors.border);
}
