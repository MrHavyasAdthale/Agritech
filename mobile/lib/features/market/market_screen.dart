import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/phase4_models.dart';
import '../../services/api_client.dart';

class MarketScreen extends ConsumerStatefulWidget {
  const MarketScreen({super.key});

  @override
  ConsumerState<MarketScreen> createState() => _MarketScreenState();
}

class _MarketScreenState extends ConsumerState<MarketScreen> {
  String _commodity = 'Tomato';

  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Market Prices')),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            DropdownButtonFormField<String>(
              initialValue: _commodity,
              decoration: const InputDecoration(labelText: 'Commodity'),
              items: const [
                DropdownMenuItem(value: 'Tomato', child: Text('Tomato')),
                DropdownMenuItem(value: 'Rice', child: Text('Rice')),
                DropdownMenuItem(value: 'Groundnut', child: Text('Groundnut')),
              ],
              onChanged: (v) => setState(() => _commodity = v ?? 'Tomato'),
            ),
            const SizedBox(height: 12),
            Expanded(
              child: FutureBuilder<MarketOverviewModel>(
                future: api.fetchMarketPrices(_commodity),
                builder: (context, snap) {
                  if (snap.connectionState == ConnectionState.waiting) {
                    return const Center(child: CircularProgressIndicator());
                  }
                  if (snap.hasError || !snap.hasData) {
                    return Center(child: Text('Unable to load prices: ${snap.error}'));
                  }
                  final m = snap.data!;
                  final spots = [
                    for (var i = 0; i < m.modalHistory.length; i++) FlSpot(i.toDouble(), m.modalHistory[i]),
                  ];
                  return ListView(
                    children: [
                      Card(
                        child: ListTile(
                          title: Text('${m.commodity} (${m.estimateLabel}) • Trend: ${m.trend}'),
                          subtitle: Text(
                            'Low: ₹${m.estimateLow.toStringAsFixed(0)} | '
                            'Likely: ₹${m.estimateLikely.toStringAsFixed(0)} | '
                            'High: ₹${m.estimateHigh.toStringAsFixed(0)} / quintal',
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      SizedBox(
                        height: 220,
                        child: LineChart(
                          LineChartData(
                            lineBarsData: [LineChartBarData(spots: spots, isCurved: true, color: Colors.orange)],
                          ),
                        ),
                      ),
                    ],
                  );
                },
              ),
            ),
          ],
        ),
      ),
    );
  }
}
