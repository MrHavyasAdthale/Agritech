import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/api_client.dart';

class DemoPanelScreen extends ConsumerStatefulWidget {
  const DemoPanelScreen({super.key});

  @override
  ConsumerState<DemoPanelScreen> createState() => _DemoPanelScreenState();
}

class _DemoPanelScreenState extends ConsumerState<DemoPanelScreen> {
  String _status = 'Select a scenario to steer the simulated field robots.';

  static const _scenarios = <(String, String, IconData)>[
    ('dry_spell', 'Dry Spell (Low Moisture)', Icons.water_drop_outlined),
    ('high_humidity', 'High Humidity (Disease Risk)', Icons.cloud_outlined),
    ('heavy_rain', 'Heavy Rain Coming', Icons.thunderstorm_outlined),
    ('heat_wave', 'Heat Wave', Icons.wb_sunny_outlined),
    ('sensor_fault', 'Sensor Fault (Out of Range)', Icons.error_outline),
    ('robot_offline', 'Robot Offline (7h)', Icons.sensors_off),
    ('pest_spotted', 'Pest Spotted (Camera Unit)', Icons.bug_report_outlined),
    ('reset', 'Reset Normal Conditions', Icons.refresh),
  ];

  Future<void> _trigger(String key) async {
    try {
      final detail = await ref.read(apiClientProvider).triggerDemoScenario(key);
      if (mounted) setState(() => _status = detail);
    } catch (e) {
      if (mounted) setState(() => _status = 'Error: $e');
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Demo Control Panel')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Text(_status, style: const TextStyle(fontWeight: FontWeight.w500)),
            ),
          ),
          const SizedBox(height: 12),
          for (final item in _scenarios)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: ElevatedButton.icon(
                style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
                icon: Icon(item.$3),
                label: Text(item.$2),
                onPressed: () => _trigger(item.$1),
              ),
            ),
        ],
      ),
    );
  }
}
