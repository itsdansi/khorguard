import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/models/health_record.dart';
import '../../data/repositories/repositories.dart';
import 'health_controller.dart';
import 'widgets/health_gauge.dart';

/// Step 3 of the flow: how is the flock doing.
///
/// Runs against the placeholder model until the trained weights land on the
/// server; the banner at the top says which is in play.
class HealthScreen extends StatelessWidget {
  const HealthScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<HealthController>(
      create: (_) => HealthController(Services.instance.health)..load(),
      child: const _HealthView(),
    );
  }
}

class _HealthView extends StatelessWidget {
  const _HealthView();

  @override
  Widget build(BuildContext context) {
    final HealthController controller = context.watch<HealthController>();
    final HealthRecord? latest = controller.latest;

    return Scaffold(
      appBar: AppBar(title: const Text('Flock health')),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: controller.load,
          color: AppColors.brandCyan,
          backgroundColor: AppColors.card,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
            children: <Widget>[
              if (controller.isPlaceholder) ...<Widget>[
                PlaceholderBanner(
                  message: controller.modelStatus == null
                      ? null
                      : 'No trained health model at '
                          '${controller.modelStatus!.modelPath}. Results below '
                          'are a placeholder and must not be used for decisions.',
                ),
                const SizedBox(height: 18),
              ],
              if (latest == null)
                const EmptyState(
                  icon: Icons.favorite_outline_rounded,
                  title: 'No assessment yet',
                  message:
                      'Take a picture of the flock, or start a live stream, '
                      'to get a health reading.',
                )
              else
                _LatestCard(record: latest),
              const SizedBox(height: 20),
              if (controller.error != null) ...<Widget>[
                _ErrorBox(message: controller.error!),
                const SizedBox(height: 16),
              ],
              Row(
                children: <Widget>[
                  Expanded(
                    child: GradientButton(
                      label: 'Assess photo',
                      icon: Icons.photo_camera_rounded,
                      busy: controller.busy,
                      onPressed: controller.busy
                          ? null
                          : () => controller.assessPhoto(),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: controller.isStreaming
                        ? OutlinedButton.icon(
                            onPressed: controller.stopStream,
                            icon: const Icon(Icons.stop_rounded, size: 18),
                            label: const Text('Stop'),
                            style: OutlinedButton.styleFrom(
                              foregroundColor: AppColors.sick,
                              side: BorderSide(
                                color: AppColors.sick.withValues(alpha: 0.5),
                              ),
                            ),
                          )
                        : OutlinedButton.icon(
                            onPressed: controller.startStream,
                            icon: const Icon(Icons.sensors_rounded, size: 18),
                            label: const Text('Live'),
                          ),
                  ),
                ],
              ),
              const SizedBox(height: 26),
              const SectionHeader(title: 'Recent assessments'),
              if (controller.history.isEmpty)
                Text(
                  'Nothing recorded yet.',
                  style: Theme.of(context).textTheme.bodySmall,
                )
              else
                ...controller.history
                    .take(12)
                    .map((HealthRecord r) => _HistoryRow(record: r)),
            ],
          ),
        ),
      ),
    );
  }
}

class _LatestCard extends StatelessWidget {
  const _LatestCard({required this.record});

  final HealthRecord record;

  @override
  Widget build(BuildContext context) {
    final Color color = AppColors.forStatus(record.status);

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: AppColors.card,
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: color.withValues(alpha: 0.4)),
      ),
      child: Column(
        children: <Widget>[
          Center(
            child: HealthGauge(score: record.score, status: record.status),
          ),
          const SizedBox(height: 10),
          StatusPill(
            label: record.statusLabel,
            color: color,
            filled: true,
          ),
          const SizedBox(height: 20),
          Row(
            children: <Widget>[
              _Count(
                label: 'Healthy',
                value: record.healthyCount,
                color: AppColors.healthy,
              ),
              _Count(
                label: 'At risk',
                value: record.atRiskCount,
                color: AppColors.atRisk,
              ),
              _Count(
                label: 'Sick',
                value: record.sickCount,
                color: AppColors.sick,
              ),
              _Count(
                label: 'Assessed',
                value: record.birdsAssessed,
                color: AppColors.textSecondary,
              ),
            ],
          ),
          if (record.indicators.isNotEmpty) ...<Widget>[
            const SizedBox(height: 20),
            const Divider(),
            const SizedBox(height: 14),
            Align(
              alignment: Alignment.centerLeft,
              child: Text(
                'SIGNALS',
                style: Theme.of(context).textTheme.labelSmall,
              ),
            ),
            const SizedBox(height: 12),
            ...record.indicators.entries.map(
              (MapEntry<String, double> e) => _IndicatorBar(
                label: e.key.replaceAll('_', ' '),
                value: e.value,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _Count extends StatelessWidget {
  const _Count({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final int value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Column(
        children: <Widget>[
          Text(
            '$value',
            style: TextStyle(
              color: color,
              fontSize: 20,
              fontWeight: FontWeight.w800,
            ),
          ),
          const SizedBox(height: 2),
          Text(
            label.toUpperCase(),
            style: Theme.of(context).textTheme.labelSmall,
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

class _IndicatorBar extends StatelessWidget {
  const _IndicatorBar({required this.label, required this.value});

  final String label;
  final double value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 11),
      child: Row(
        children: <Widget>[
          SizedBox(
            width: 92,
            child: Text(
              label,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
          Expanded(
            child: ClipRRect(
              borderRadius: BorderRadius.circular(100),
              child: LinearProgressIndicator(
                value: value.clamp(0.0, 1.0),
                minHeight: 7,
                backgroundColor: AppColors.border,
                valueColor: AlwaysStoppedAnimation<Color>(
                  value >= 0.8
                      ? AppColors.healthy
                      : value >= 0.65
                          ? AppColors.atRisk
                          : AppColors.sick,
                ),
              ),
            ),
          ),
          const SizedBox(width: 10),
          SizedBox(
            width: 34,
            child: Text(
              (value * 100).toStringAsFixed(0),
              textAlign: TextAlign.right,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
        ],
      ),
    );
  }
}

class _HistoryRow extends StatelessWidget {
  const _HistoryRow({required this.record});

  final HealthRecord record;

  @override
  Widget build(BuildContext context) {
    final Color color = AppColors.forStatus(record.status);

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
        decoration: BoxDecoration(
          color: AppColors.card,
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          border: Border.all(color: AppColors.border),
        ),
        child: Row(
          children: <Widget>[
            Container(
              width: 4,
              height: 34,
              decoration: BoxDecoration(
                color: color,
                borderRadius: BorderRadius.circular(100),
              ),
            ),
            const SizedBox(width: 13),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    record.statusLabel,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  Text(
                    '${record.birdsAssessed} birds  ·  '
                    '${Fmt.ago(record.createdAt)}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
            ),
            Text(
              record.score.toStringAsFixed(0),
              style: TextStyle(
                color: color,
                fontSize: 18,
                fontWeight: FontWeight.w800,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(
        color: AppColors.sick.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        border: Border.all(color: AppColors.sick.withValues(alpha: 0.4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          const Icon(Icons.error_outline_rounded,
              color: AppColors.sick, size: 18),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                color: AppColors.sick,
                fontSize: 12.5,
                height: 1.4,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
