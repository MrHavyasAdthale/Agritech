import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/phase2_models.dart';
import '../../services/api_client.dart';

class AlertsScreen extends ConsumerStatefulWidget {
  const AlertsScreen({super.key});

  @override
  ConsumerState<AlertsScreen> createState() => _AlertsScreenState();
}

class _AlertsScreenState extends ConsumerState<AlertsScreen> {
  Color _severityColor(String severity) {
    switch (severity) {
      case 'high':
        return Colors.red;
      case 'medium':
        return Colors.amber.shade700;
      default:
        return Colors.blueGrey;
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Smart Alerts')),
      body: FutureBuilder<List<AlertModel>>(
        future: api.fetchAlerts(),
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError || !snap.hasData) {
            return Center(child: Text('Unable to load alerts: ${snap.error}'));
          }
          final alerts = snap.data!;
          if (alerts.isEmpty) {
            return const Center(child: Text('No alerts right now.'));
          }
          return ListView.builder(
            padding: const EdgeInsets.all(12),
            itemCount: alerts.length,
            itemBuilder: (context, idx) {
              final alert = alerts[idx];
              return Card(
                child: ListTile(
                  leading: Icon(Icons.warning_amber_rounded, color: _severityColor(alert.severity)),
                  title: Text(alert.message),
                  subtitle: Text('${alert.reason}\nPlot: ${alert.plotId} • Severity: ${alert.severity}'),
                  isThreeLine: true,
                  trailing: alert.acknowledged
                      ? const Icon(Icons.check_circle, color: Colors.green)
                      : TextButton(
                          onPressed: () async {
                            await api.acknowledgeAlert(alert.id);
                            if (mounted) setState(() {});
                          },
                          child: const Text('Ack'),
                        ),
                ),
              );
            },
          );
        },
      ),
    );
  }
}
