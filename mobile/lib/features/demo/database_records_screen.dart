import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/api_client.dart';
import '../../theme/agri_theme.dart';

class DatabaseRecordsScreen extends ConsumerStatefulWidget {
  const DatabaseRecordsScreen({super.key});

  @override
  ConsumerState<DatabaseRecordsScreen> createState() => _DatabaseRecordsScreenState();
}

class _DatabaseRecordsScreenState extends ConsumerState<DatabaseRecordsScreen> {
  late Future<Map<String, dynamic>> _future;

  @override
  void initState() {
    super.initState();
    _future = ref.read(apiClientProvider).fetchDatabaseOverview();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AgriColors.canvas,
      appBar: AppBar(
        title: const Text('Database Records'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => setState(() {
              _future = ref.read(apiClientProvider).fetchDatabaseOverview();
            }),
          ),
        ],
      ),
      body: FutureBuilder<Map<String, dynamic>>(
        future: _future,
        builder: (context, snap) {
          if (!snap.hasData) {
            if (snap.hasError) {
              return Center(child: Text('Error: ${snap.error}'));
            }
            return const Center(child: CircularProgressIndicator(color: AgriColors.lime));
          }
          final data = snap.data!;
          final users = (data['users'] as List<dynamic>?) ?? const [];
          final rovers = (data['rovers'] as List<dynamic>?) ?? const [];
          final plots = (data['plots'] as List<dynamic>?) ?? const [];

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              Text('USERS TABLE (${users.length})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12, letterSpacing: 1.2)),
              const SizedBox(height: 8),
              for (final u in users)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.person_outline, color: AgriColors.lime),
                    title: Text('${u['name']} (${u['phone']})'),
                    subtitle: Text(
                      'Role: ${u['role']} • Rover: ${u['rover_id'] ?? 'None'} • Plots Held: ${u['plot_count']}\n'
                      'Last Login: ${u['last_login_at'] ?? 'N/A'}',
                    ),
                  ),
                ),
              const SizedBox(height: 16),
              Text('ROVERS / DEVICES TABLE (${rovers.length})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12, letterSpacing: 1.2)),
              const SizedBox(height: 8),
              for (final r in rovers)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.precision_manufacturing_outlined, color: AgriColors.gold),
                    title: Text('${r['id']} (${r['status']})'),
                    subtitle: Text(
                      'Plot: ${r['plot_id']} • Owner: ${r['owner_user_id'] ?? 'N/A'} • Battery: ${r['battery']}%\n'
                      'Moisture: ${r['latest_moisture'] ?? '--'}% • Temp: ${r['latest_soil_temp'] ?? '--'}°C • pH: ${r['latest_ph'] ?? '--'} • Samples: ${r['total_samples_collected']}',
                    ),
                  ),
                ),
              const SizedBox(height: 16),
              Text('PLOTS TABLE (${plots.length})', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12, letterSpacing: 1.2)),
              const SizedBox(height: 8),
              for (final p in plots)
                Card(
                  child: ListTile(
                    leading: const Icon(Icons.map_outlined, color: AgriColors.lime),
                    title: Text('${p['name']} (${p['id']})'),
                    subtitle: Text('Crop: ${p['current_crop']} • Area: ${p['area_acres']} ac'),
                  ),
                ),
            ],
          );
        },
      ),
    );
  }
}
