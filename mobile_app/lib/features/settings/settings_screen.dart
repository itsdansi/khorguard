import 'package:flutter/material.dart';

import '../../core/config/api_endpoints.dart';
import '../../core/config/app_config.dart';
import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/local/database_helper.dart';
import '../../data/local/seed_data.dart';
import '../../data/models/flock.dart';
import '../../data/remote/api_client.dart';
import '../../data/repositories/repositories.dart';

/// Server address, which flock is active, and the local data controls.
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final TextEditingController _url =
      TextEditingController(text: AppConfig.baseUrl);

  List<Flock> _flocks = <Flock>[];
  String? _activeFlockId = AppConfig.activeFlockId;
  String? _reachability;
  bool _checking = false;

  @override
  void initState() {
    super.initState();
    _loadFlocks();
  }

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _loadFlocks() async {
    final List<Flock> flocks = await Services.instance.farm.flocks();
    if (!mounted) return;
    setState(() => _flocks = flocks);
  }

  Future<void> _saveUrl() async {
    await AppConfig.setBaseUrl(_url.text);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text('Server set to ${AppConfig.baseUrl}')),
    );
    await _check();
  }

  Future<void> _check() async {
    setState(() {
      _checking = true;
      _reachability = null;
    });

    try {
      await ApiClient().getJson(ApiEndpoints.health);
      _reachability = 'Reachable';
    } on ApiException catch (e) {
      _reachability = e.message;
    } catch (e) {
      _reachability = e.toString();
    }

    if (!mounted) return;
    setState(() => _checking = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: <Widget>[
            const SectionHeader(title: 'Server'),
            TextField(
              controller: _url,
              keyboardType: TextInputType.url,
              autocorrect: false,
              decoration: const InputDecoration(
                hintText: 'http://192.168.1.10:8000',
                prefixIcon: Icon(Icons.dns_outlined, size: 19),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'On a real phone this must be the computer\'s address on the '
              'same network, not localhost. The Android emulator reaches the '
              'host on 10.0.2.2.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 14),
            Row(
              children: <Widget>[
                Expanded(
                  child: GradientButton(
                    label: 'Save',
                    icon: Icons.check_rounded,
                    onPressed: _saveUrl,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: _checking ? null : _check,
                    icon: const Icon(Icons.wifi_tethering_rounded, size: 18),
                    label: const Text('Test'),
                  ),
                ),
              ],
            ),
            if (_reachability != null) ...<Widget>[
              const SizedBox(height: 12),
              StatusPill(
                label: _reachability!,
                color: _reachability == 'Reachable'
                    ? AppColors.healthy
                    : AppColors.sick,
                icon: _reachability == 'Reachable'
                    ? Icons.check_rounded
                    : Icons.close_rounded,
              ),
            ],
            const SizedBox(height: 28),
            const SectionHeader(title: 'Active flock'),
            Text(
              'Detections and health readings are filed against this flock.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 12),
            if (_flocks.isEmpty)
              Text(
                'No flocks found. Seed the backend with '
                '`python -m scripts.seed_db`, or load the sample data below.',
                style: Theme.of(context).textTheme.bodySmall,
              )
            else
              Container(
                decoration: BoxDecoration(
                  color: AppColors.card,
                  borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
                  border: Border.all(color: AppColors.border),
                ),
                child: Column(
                  children: _flocks
                      .map(
                        (Flock f) => RadioListTile<String>(
                          value: f.id,
                          groupValue: _activeFlockId,
                          onChanged: (String? value) async {
                            await AppConfig.setActiveFlockId(value);
                            setState(() => _activeFlockId = value);
                          },
                          activeColor: AppColors.brandCyan,
                          title: Text(
                            f.name,
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                          subtitle: Text(
                            <String?>[f.shedLabel, f.breed]
                                .whereType<String>()
                                .join('  ·  '),
                            style: Theme.of(context).textTheme.bodySmall,
                          ),
                        ),
                      )
                      .toList(),
                ),
              ),
            const SizedBox(height: 28),
            const SectionHeader(title: 'Local data'),
            OutlinedButton.icon(
              onPressed: () async {
                final bool seeded = await SeedData.seedIfEmpty();
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(
                  SnackBar(
                    content: Text(
                      seeded
                          ? 'Sample data loaded.'
                          : 'Database already has data.',
                    ),
                  ),
                );
                _loadFlocks();
              },
              icon: const Icon(Icons.auto_awesome_outlined, size: 18),
              label: const Text('Load sample data'),
            ),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: () async {
                await DatabaseHelper.instance.clear();
                if (!context.mounted) return;
                ScaffoldMessenger.of(context).showSnackBar(
                  const SnackBar(content: Text('Local data cleared.')),
                );
                _loadFlocks();
              },
              icon: const Icon(Icons.delete_outline_rounded, size: 18),
              label: const Text('Clear local data'),
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.sick,
                side: BorderSide(color: AppColors.sick.withValues(alpha: 0.4)),
              ),
            ),
            const SizedBox(height: 28),
            Center(
              child: Column(
                children: <Widget>[
                  const ShieldMark(size: 44),
                  const SizedBox(height: 10),
                  Text(
                    'Khor Guard 0.1.0',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
