import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../models/phase1_models.dart';
import '../../services/api_client.dart';
import '../../services/rover_scheduler.dart';
import '../../theme/agri_theme.dart';
import 'plot_detail_screen.dart';

class PlotsScreen extends ConsumerStatefulWidget {
  const PlotsScreen({super.key});

  @override
  ConsumerState<PlotsScreen> createState() => _PlotsScreenState();
}

class _PlotsScreenState extends ConsumerState<PlotsScreen> {
  bool _showMap = false;
  final MapController _mapCtrl = MapController();

  Color _healthColor(String status) {
    switch (status) {
      case 'good':
        return AgriColors.lime;
      case 'attention':
        return AgriColors.gold;
      case 'act_now':
        return AgriColors.danger;
      default:
        return AgriColors.textSecondary;
    }
  }

  @override
  Widget build(BuildContext context) {
    final plotsAsync = ref.watch(plotsProvider);

    return Scaffold(
      backgroundColor: AgriColors.canvas,
      appBar: AppBar(
        title: const Text('Your Farm Plots'),
        actions: [
          IconButton(
            tooltip: _showMap ? 'List View' : 'Map View',
            icon: Icon(_showMap ? Icons.view_agenda_outlined : Icons.map_outlined, color: AgriColors.textPrimary),
            onPressed: () => setState(() => _showMap = !_showMap),
          ),
        ],
      ),
      body: AgriAtmosphericBackground(
        showContourLines: !_showMap,
        child: plotsAsync.when(
          loading: () => const Center(child: CircularProgressIndicator(color: AgriColors.lime)),
          error: (err, _) => Center(
            child: AgriGlassCard(
              margin: const EdgeInsets.all(20),
              child: Text('Offline or error: $err', style: const TextStyle(color: AgriColors.textSecondary)),
            ),
          ),
          data: (allPlots) {
            final configuredPlotId = ref.watch(configuredPlotIdProvider);
            final plots = configuredPlotId != null
                ? allPlots.where((p) => p.id == configuredPlotId).toList()
                : allPlots;
            if (plots.isEmpty) {
              return const Center(
                child: AgriGlassCard(
                  margin: EdgeInsets.all(20),
                  child: Text('No plots yet.', style: TextStyle(color: AgriColors.textSecondary)),
                ),
              );
            }
            if (_showMap) {
              return _buildPlotMap(plots);
            }
            return ListView.builder(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
              itemCount: plots.length,
              itemBuilder: (context, idx) {
                final plot = plots[idx];
                final statusColor = _healthColor(plot.healthStatus);
                void openDetail() {
                  Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => PlotDetailScreen(plot: plot)),
                  );
                }

                return AgriGlassCard(
                  margin: const EdgeInsets.only(bottom: 14),
                  glow: plot.healthStatus == 'good',
                  onTap: openDetail,
                  padding: const EdgeInsets.all(18),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          AgriPillBadge(
                            label: plot.currentCrop.toUpperCase(),
                            icon: Icons.eco_outlined,
                            color: AgriColors.lime,
                          ),
                          const SizedBox(width: 8),
                          AgriPillBadge(
                            label: plot.healthStatus.replaceAll('_', ' ').toUpperCase(),
                            color: statusColor,
                          ),
                          const Spacer(),
                          AgriGlowRingIcon(
                            size: 40,
                            icon: Icons.landscape_outlined,
                            accentColor: statusColor,
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Text(
                        plot.name,
                        style: const TextStyle(
                          fontSize: 19,
                          fontWeight: FontWeight.w700,
                          color: AgriColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              '${plot.areaAcres.toStringAsFixed(2)} acres (${plot.areaHectares.toStringAsFixed(2)} ha)\n'
                              'GPS: ${plot.centroidLat.toStringAsFixed(4)}, ${plot.centroidLon.toStringAsFixed(4)}',
                              style: const TextStyle(
                                color: AgriColors.textSecondary,
                                fontSize: 12.5,
                                height: 1.4,
                              ),
                            ),
                          ),
                          AgriCircleArrowButton(onTap: openDetail, highlighted: true),
                        ],
                      ),
                    ],
                  ),
                );
              },
            );
          },
        ),
      ),
    );
  }

  Widget _buildPlotMap(List<PlotModel> plots) {
    final patrol = ref.watch(roverSchedulerProvider);
    final center = LatLng(plots.first.centroidLat, plots.first.centroidLon);
    final roverPoint = (patrol.roverLat != null && patrol.roverLon != null)
        ? LatLng(patrol.roverLat!, patrol.roverLon!)
        : center;
    return FlutterMap(
      mapController: _mapCtrl,
      options: MapOptions(initialCenter: center, initialZoom: 18.0, maxZoom: 20.0),
      children: [
        TileLayer(
          urlTemplate: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
          maxNativeZoom: 20,
          userAgentPackageName: 'com.agrisense.mobile',
        ),
        PolygonLayer(
          polygons: plots
              .map(
                (p) => Polygon(
                  points: p.coordinates.map((pt) => LatLng(pt[1], pt[0])).toList(),
                  color: AgriColors.lime.withValues(alpha: 0.25),
                  borderColor: AgriColors.lime,
                  borderStrokeWidth: 2.5,
                  label: p.name,
                ),
              )
              .toList(),
        ),
        if (patrol.recentPath.length >= 2)
          PolylineLayer(
            polylines: [
              Polyline(
                points: patrol.recentPath,
                color: AgriColors.gold,
                strokeWidth: 3.0,
              ),
            ],
          ),
        MarkerLayer(
          markers: [
            Marker(
              point: roverPoint,
              width: 44,
              height: 44,
              child: Container(
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: AgriColors.lime.withValues(alpha: 0.25),
                  border: Border.all(color: AgriColors.lime, width: 2),
                ),
                child: const Icon(Icons.directions_car_filled_rounded, color: AgriColors.lime, size: 22),
              ),
            ),
          ],
        ),
      ],
    );
  }
}
