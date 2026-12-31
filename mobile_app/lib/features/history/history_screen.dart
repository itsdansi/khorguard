import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/models/detection_result.dart';
import '../../data/models/health_record.dart';
import '../../data/models/segmentation_frame.dart';
import '../../data/repositories/repositories.dart';

/// Everything recorded on this phone, across the three features.
///
/// Reads from the local database only, so it works with no connection.
class HistoryScreen extends StatefulWidget {
  const HistoryScreen({super.key});

  @override
  State<HistoryScreen> createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen>
    with SingleTickerProviderStateMixin {
  late final TabController _tabs = TabController(length: 3, vsync: this);

  List<DetectionResult> _detections = <DetectionResult>[];
  List<SegmentationSummary> _sessions = <SegmentationSummary>[];
  List<HealthRecord> _health = <HealthRecord>[];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final List<DetectionResult> detections =
        await Services.instance.detection.history();
    final List<SegmentationSummary> sessions =
        await Services.instance.segmentation.history();
    final List<HealthRecord> health =
        await Services.instance.health.history();

    if (!mounted) {
      return;
    }

    setState(() {
      _detections = detections;
      _sessions = sessions;
      _health = health;
      _loading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('History'),
        bottom: TabBar(
          controller: _tabs,
          labelColor: AppColors.brandCyan,
          unselectedLabelColor: AppColors.textSecondary,
          indicatorColor: AppColors.brandCyan,
          tabs: const <Tab>[
            Tab(text: 'Detections'),
            Tab(text: 'Streams'),
            Tab(text: 'Health'),
          ],
        ),
      ),
      body: _loading
          ? const Center(child: ShieldMark(size: 64, spinning: true))
          : TabBarView(
              controller: _tabs,
              children: <Widget>[
                _DetectionList(items: _detections),
                _SessionList(items: _sessions),
                _HealthList(items: _health),
              ],
            ),
    );
  }
}

class _DetectionList extends StatelessWidget {
  const _DetectionList({required this.items});

  final List<DetectionResult> items;

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) {
      return const EmptyState(
        icon: Icons.photo_camera_outlined,
        title: 'No detections yet',
        message: 'Scans you run will be listed here.',
      );
    }

    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: items.length,
      itemBuilder: (BuildContext context, int i) {
        final DetectionResult item = items[i];
        final Color color =
            item.isChicken ? AppColors.healthy : AppColors.textSecondary;

        return _Row(
          leading: Icon(
            item.isChicken ? Icons.check_circle_rounded : Icons.remove_circle_outline,
            color: color,
            size: 22,
          ),
          title: item.isChicken
              ? '${item.chickenCount} bird${item.chickenCount == 1 ? '' : 's'}'
              : 'No chicken',
          subtitle:
              '${Fmt.ago(item.createdAt)}  ·  ${Fmt.ms(item.inferenceMs)}',
          trailing: item.isChicken ? item.confidenceLabel : null,
          trailingColor: color,
        );
      },
    );
  }
}

class _SessionList extends StatelessWidget {
  const _SessionList({required this.items});

  final List<SegmentationSummary> items;

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) {
      return const EmptyState(
        icon: Icons.sensors_outlined,
        title: 'No streams yet',
        message: 'Live segmentation sessions will be listed here.',
      );
    }

    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: items.length,
      itemBuilder: (BuildContext context, int i) {
        final SegmentationSummary item = items[i];

        return _Row(
          leading: const Icon(
            Icons.sensors_rounded,
            color: AppColors.brandCyan,
            size: 22,
          ),
          title: '${item.totalFrames} frames',
          subtitle:
              '${item.avgObjectsPerFrame.toStringAsFixed(1)} avg  ·  '
              'peak ${item.peakObjects}  ·  ${item.avgFps.toStringAsFixed(1)} fps',
          trailing: '${item.totalDetections}',
          trailingColor: AppColors.brandMint,
        );
      },
    );
  }
}

class _HealthList extends StatelessWidget {
  const _HealthList({required this.items});

  final List<HealthRecord> items;

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) {
      return const EmptyState(
        icon: Icons.favorite_outline_rounded,
        title: 'No assessments yet',
        message: 'Health readings will be listed here.',
      );
    }

    return ListView.builder(
      padding: const EdgeInsets.all(16),
      itemCount: items.length,
      itemBuilder: (BuildContext context, int i) {
        final HealthRecord item = items[i];
        final Color color = AppColors.forStatus(item.status);

        return _Row(
          leading: Icon(Icons.favorite_rounded, color: color, size: 20),
          title: item.statusLabel,
          subtitle:
              '${item.birdsAssessed} birds  ·  ${Fmt.ago(item.createdAt)}',
          trailing: item.score.toStringAsFixed(0),
          trailingColor: color,
        );
      },
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({
    required this.leading,
    required this.title,
    required this.subtitle,
    this.trailing,
    this.trailingColor,
  });

  final Widget leading;
  final String title;
  final String subtitle;
  final String? trailing;
  final Color? trailingColor;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        decoration: BoxDecoration(
          color: AppColors.card,
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          border: Border.all(color: AppColors.border),
        ),
        child: Row(
          children: <Widget>[
            leading,
            const SizedBox(width: 13),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(title, style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 2),
                  Text(subtitle,
                      style: Theme.of(context).textTheme.bodySmall),
                ],
              ),
            ),
            if (trailing != null)
              Text(
                trailing!,
                style: TextStyle(
                  color: trailingColor ?? AppColors.textPrimary,
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                ),
              ),
          ],
        ),
      ),
    );
  }
}
