import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../services/api_client.dart';

class OutbreakScreen extends ConsumerWidget {
  const OutbreakScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Community Outbreak Map (Roadmap)')),
      body: FutureBuilder<List<Map<String, dynamic>>>(
        future: api.fetchOutbreaks(),
        builder: (context, snap) {
          if (snap.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          final clusters = snap.data ?? [];
          final center = clusters.isNotEmpty
              ? LatLng((clusters.first['area_lat'] as num).toDouble(), (clusters.first['area_lon'] as num).toDouble())
              : const LatLng(16.506, 80.648);

          return Column(
            children: [
              const Padding(
                padding: EdgeInsets.all(8),
                child: Chip(label: Text('Area-level clusters only (~1 km) • Privacy Protected (G7)')),
              ),
              Expanded(
                child: FlutterMap(
                  options: MapOptions(initialCenter: center, initialZoom: 13),
                  children: [
                    TileLayer(
                      urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                      userAgentPackageName: 'com.agrisense.mobile',
                    ),
                    CircleLayer(
                      circles: clusters
                          .map(
                            (c) => CircleMarker(
                              point: LatLng((c['area_lat'] as num).toDouble(), (c['area_lon'] as num).toDouble()),
                              radius: 28,
                              color: Colors.red.withValues(alpha: 0.35),
                              borderColor: Colors.red,
                              borderStrokeWidth: 2,
                            ),
                          )
                          .toList(),
                    ),
                  ],
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
