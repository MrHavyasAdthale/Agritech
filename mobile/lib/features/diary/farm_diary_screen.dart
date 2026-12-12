import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/api_client.dart';

class FarmDiaryScreen extends ConsumerStatefulWidget {
  const FarmDiaryScreen({super.key});

  @override
  ConsumerState<FarmDiaryScreen> createState() => _FarmDiaryScreenState();
}

class _FarmDiaryScreenState extends ConsumerState<FarmDiaryScreen> {
  final String _plotId = 'PLOT-001';

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Farm Diary & Expenses (Roadmap)')),
      body: FutureBuilder<Map<String, dynamic>>(
        future: api.fetchDiary(_plotId),
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snap.hasError || !snap.hasData) {
            return Center(child: Text('Unable to load diary: ${snap.error}'));
          }
          final diary = snap.data!;
          final entries = diary['entries'] as List<dynamic>;
          return ListView(
            padding: const EdgeInsets.all(12),
            children: [
              Card(
                child: ListTile(
                  title: Text('Plot $_plotId Profit Summary'),
                  subtitle: Text(
                    'Expenses: ₹${diary['total_expenses']} • '
                    'Sales: ₹${diary['total_sales']} • '
                    'Net: ₹${diary['net_profit']}',
                  ),
                ),
              ),
              const SizedBox(height: 8),
              if (entries.isEmpty)
                const Card(child: ListTile(title: Text('No diary entries recorded yet.')))
              else
                for (final e in entries)
                  Card(
                    child: ListTile(
                      title: Text('${e['category']} • ₹${e['amount']}'),
                      subtitle: Text('${e['entry_date']} • ${e['note']}'),
                    ),
                  ),
            ],
          );
        },
      ),
    );
  }
}
