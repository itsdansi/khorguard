import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/utils/formatters.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/models/alert.dart';
import '../../data/models/flock.dart';
import '../../data/repositories/repositories.dart';
import '../detection/detection_screen.dart';
import '../health/health_screen.dart';
import '../history/history_screen.dart';
import '../segmentation/segmentation_screen.dart';
import '../settings/settings_screen.dart';

/// The shell: a dashboard plus the bottom navigation between the four features.
class HomeShell extends StatefulWidget {
  const HomeShell({super.key});

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;

  static const List<Widget> _pages = <Widget>[
    DashboardScreen(),
    DetectionScreen(),
    SegmentationScreen(),
    HealthScreen(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(index: _index, children: _pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (int value) => setState(() => _index = value),
        destinations: const <NavigationDestination>[
          NavigationDestination(
            icon: Icon(Icons.space_dashboard_outlined),
            selectedIcon: Icon(Icons.space_dashboard_rounded),
            label: 'Overview',
          ),
          NavigationDestination(
            icon: Icon(Icons.photo_camera_outlined),
            selectedIcon: Icon(Icons.photo_camera_rounded),
            label: 'Detect',
          ),
          NavigationDestination(
            icon: Icon(Icons.sensors_outlined),
            selectedIcon: Icon(Icons.sensors_rounded),
            label: 'Live',
          ),
          NavigationDestination(
            icon: Icon(Icons.favorite_outline_rounded),
            selectedIcon: Icon(Icons.favorite_rounded),
            label: 'Health',
          ),
        ],
      ),
    );
  }
}

/// The first thing a farmer sees: flock, today's activity, what needs a look.
class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});

  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  List<Flock> _flocks = <Flock>[];
  List<FarmAlert> _alerts = <FarmAlert>[];
  int _detectionsToday = 0;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);

    final List<Flock> flocks = await Services.instance.farm.flocks();
    final List<FarmAlert> alerts = await Services.instance.farm.alerts();
    final int today = await Services.instance.detection.countToday();

    if (!mounted) {
      return;
    }

    setState(() {
      _flocks = flocks;
      _alerts = alerts;
      _detectionsToday = today;
      _loading = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final Flock? flock = _flocks.isEmpty ? null : _flocks.first;

    return Scaffold(
      appBar: AppBar(
        titleSpacing: 16,
        title: Row(
          children: <Widget>[
            const ShieldMark(size: 30),
            const SizedBox(width: 10),
            const Text('Khor Guard'),
          ],
        ),
        actions: <Widget>[
          IconButton(
            tooltip: 'History',
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => const HistoryScreen(),
              ),
            ),
            icon: const Icon(Icons.receipt_long_outlined),
          ),
          IconButton(
            tooltip: 'Settings',
            onPressed: () async {
              await Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const SettingsScreen(),
                ),
              );
              _load();
            },
            icon: const Icon(Icons.settings_outlined),
          ),
        ],
      ),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _load,
          color: AppColors.brandCyan,
          backgroundColor: AppColors.card,
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
            children: <Widget>[
              if (_loading)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 40),
                  child: Center(child: ShieldMark(size: 64, spinning: true)),
                )
              else ...<Widget>[
                if (flock != null) _FlockCard(flock: flock),
                const SizedBox(height: 20),
                const SectionHeader(title: 'Today'),
                GridView.count(
                  crossAxisCount: 2,
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  mainAxisSpacing: 10,
                  crossAxisSpacing: 10,
                  childAspectRatio: 1.9,
                  children: <Widget>[
                    StatTile(
                      label: 'Detections',
                      value: '$_detectionsToday',
                      caption: 'scans today',
                      accent: AppColors.brandCyan,
                    ),
                    StatTile(
                      label: 'Open alerts',
                      value: '${_alerts.where((FarmAlert a) => !a.isRead).length}',
                      caption: 'need a look',
                      accent: _alerts.any((FarmAlert a) => a.severity == 'critical')
                          ? AppColors.sick
                          : AppColors.textPrimary,
                    ),
                    StatTile(
                      label: 'Flocks',
                      value: '${_flocks.length}',
                      caption: 'in this farm',
                    ),
                    StatTile(
                      label: 'Birds',
                      value: '${_flocks.fold<int>(0, (int s, Flock f) => s + f.currentCount)}',
                      caption: 'alive now',
                      accent: AppColors.brandMint,
                    ),
                  ],
                ),
                const SizedBox(height: 24),
                const SectionHeader(title: 'Needs attention'),
                if (_alerts.isEmpty)
                  Text(
                    'Nothing flagged. ',
                    style: Theme.of(context).textTheme.bodySmall,
                  )
                else
                  ..._alerts.take(5).map((FarmAlert a) => _AlertRow(alert: a)),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _FlockCard extends StatelessWidget {
  const _FlockCard({required this.flock});

  final Flock flock;

  @override
  Widget build(BuildContext context) {
    final int? age = flock.ageInDays;

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: <Color>[
            AppColors.brandDeep.withValues(alpha: 0.35),
            AppColors.card,
          ],
        ),
        borderRadius: BorderRadius.circular(AppTheme.radius),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      flock.name,
                      style: Theme.of(context).textTheme.headlineSmall,
                    ),
                    const SizedBox(height: 3),
                    Text(
                      <String?>[
                        flock.shedLabel,
                        flock.breed,
                        age == null ? null : 'day $age',
                      ].whereType<String>().join('  ·  '),
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
              StatusPill(
                label: flock.stage,
                color: AppColors.brandCyan,
              ),
            ],
          ),
          const SizedBox(height: 18),
          Row(
            children: <Widget>[
              _Mini(label: 'Placed', value: '${flock.initialCount}'),
              _Mini(label: 'Alive', value: '${flock.currentCount}'),
              _Mini(
                label: 'Mortality',
                value: Fmt.percent(flock.mortalityRate, decimals: 1),
                accent: flock.mortalityRate > 5
                    ? AppColors.sick
                    : flock.mortalityRate > 3.5
                        ? AppColors.atRisk
                        : AppColors.healthy,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _Mini extends StatelessWidget {
  const _Mini({required this.label, required this.value, this.accent});

  final String label;
  final String value;
  final Color? accent;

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
            style: TextStyle(
              color: accent ?? AppColors.textPrimary,
              fontSize: 18,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }
}

class _AlertRow extends StatelessWidget {
  const _AlertRow({required this.alert});

  final FarmAlert alert;

  @override
  Widget build(BuildContext context) {
    final Color color = AppColors.forSeverity(alert.severity);

    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.card,
          borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
          border: Border.all(
            color: alert.isRead ? AppColors.border : color.withValues(alpha: 0.4),
          ),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: <Widget>[
            Icon(
              alert.severity == 'critical'
                  ? Icons.error_rounded
                  : alert.severity == 'warning'
                      ? Icons.warning_amber_rounded
                      : Icons.info_outline_rounded,
              color: color,
              size: 19,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: <Widget>[
                  Text(
                    alert.title,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  if (alert.body != null) ...<Widget>[
                    const SizedBox(height: 3),
                    Text(
                      alert.body!,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
