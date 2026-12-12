import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../services/rover_scheduler.dart';
import '../theme/agri_theme.dart';
import 'field_3d_sim_view.dart';

class RoverStatusBar extends ConsumerWidget {
  const RoverStatusBar({super.key});

  String _formatCountdown(int seconds) {
    final m = (seconds ~/ 60).toString().padLeft(2, '0');
    final s = (seconds % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  void _openLiveLocationSheet(BuildContext context) {
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: AgriColors.canvasDeep,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
        side: BorderSide(color: AgriColors.borderLime),
      ),
      builder: (_) => const _LiveRoverLocationSheet(),
    );
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final patrol = ref.watch(roverSchedulerProvider);
    final coordsText = (patrol.roverLat != null && patrol.roverLon != null)
        ? '${patrol.roverLat!.toStringAsFixed(4)}, ${patrol.roverLon!.toStringAsFixed(4)}'
        : 'Locating...';

    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
      child: AgriGlassCard(
        glow: patrol.isPatrolling,
        radius: 16,
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        onTap: () => _openLiveLocationSheet(context),
        child: Row(
          children: [
            Container(
              width: 10,
              height: 10,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: patrol.isPatrolling ? AgriColors.lime : AgriColors.gold,
                boxShadow: [
                  BoxShadow(
                    color: (patrol.isPatrolling ? AgriColors.lime : AgriColors.gold)
                        .withValues(alpha: 0.65),
                    blurRadius: 8,
                    spreadRadius: 1,
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Row(
                    children: [
                      Text(
                        patrol.robotId,
                        style: const TextStyle(
                          color: AgriColors.lime,
                          fontSize: 11.5,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.5,
                        ),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          '• ${patrol.statusText}',
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            color: AgriColors.textPrimary,
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    patrol.isPatrolling
                        ? 'Live GPS: $coordsText  •  ${patrol.totalPointsCollected} pts'
                        : 'At ${patrol.currentPlotName} ($coordsText)  •  Next run ${_formatCountdown(patrol.secondsUntilNextRun)}',
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: AgriColors.textSecondary,
                      fontSize: 11,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 8),
            const AgriPillBadge(
              label: 'TRACK',
              icon: Icons.my_location,
            ),
          ],
        ),
      ),
    );
  }
}

class _LiveRoverLocationSheet extends ConsumerStatefulWidget {
  const _LiveRoverLocationSheet();

  @override
  ConsumerState<_LiveRoverLocationSheet> createState() => _LiveRoverLocationSheetState();
}

class _LiveRoverLocationSheetState extends ConsumerState<_LiveRoverLocationSheet> {
  bool _show3D = true;

  String _formatCountdown(int seconds) {
    final m = (seconds ~/ 60).toString().padLeft(2, '0');
    final s = (seconds % 60).toString().padLeft(2, '0');
    return '${m}m ${s}s';
  }

  @override
  Widget build(BuildContext context) {
    final patrol = ref.watch(roverSchedulerProvider);
    final center = LatLng(patrol.roverLat ?? 16.5065, patrol.roverLon ?? 80.6480);

    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(18, 14, 18, 20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Center(
              child: Container(
                width: 42,
                height: 4,
                decoration: BoxDecoration(
                  color: AgriColors.borderTopLit,
                  borderRadius: BorderRadius.circular(999),
                ),
              ),
            ),
            const SizedBox(height: 14),
            Row(
              children: [
                const AgriGlowRingIcon(size: 40, icon: Icons.view_in_ar_outlined),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${patrol.robotId} 3D Field Simulation',
                        style: const TextStyle(
                          color: AgriColors.textPrimary,
                          fontSize: 16.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      Text(
                        patrol.statusText,
                        style: const TextStyle(color: AgriColors.textSecondary, fontSize: 12),
                      ),
                    ],
                  ),
                ),
                OutlinedButton.icon(
                  icon: Icon(_show3D ? Icons.satellite_alt : Icons.view_in_ar, size: 15),
                  label: Text(_show3D ? 'Satellite' : '3D Sim', style: const TextStyle(fontSize: 11.5)),
                  onPressed: () => setState(() => _show3D = !_show3D),
                ),
              ],
            ),
            const SizedBox(height: 14),
            ClipRRect(
              borderRadius: BorderRadius.circular(18),
              child: SizedBox(
                height: 340,
                child: _show3D
                    ? Field3DSimView(
                        plotCoords: patrol.activePlotCoords,
                        roverPos: center,
                        trail: patrol.recentPath,
                        isPatrolling: patrol.isPatrolling,
                      )
                    : FlutterMap(
                        options: MapOptions(
                          initialCenter: center,
                          initialZoom: 18.2,
                          maxZoom: 20.0,
                        ),
                        children: [
                          TileLayer(
                            urlTemplate: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
                            maxNativeZoom: 20,
                            userAgentPackageName: 'com.agrisense.mobile',
                          ),
                          if (patrol.activePlotCoords.length >= 3)
                            PolygonLayer(
                              polygons: [
                                Polygon(
                                  points: patrol.activePlotCoords.map((pt) => LatLng(pt[1], pt[0])).toList(),
                                  color: AgriColors.lime.withValues(alpha: 0.22),
                                  borderColor: AgriColors.lime,
                                  borderStrokeWidth: 2.5,
                                ),
                              ],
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
                                point: center,
                                width: 48,
                                height: 48,
                                child: const _SimulatedRoverIcon(),
                              ),
                            ],
                          ),
                        ],
                      ),
              ),
            ),
            const SizedBox(height: 14),
            AgriGlassCard(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  _infoCol('Plot', patrol.currentPlotName),
                  _infoCol(
                    'Moisture',
                    patrol.latestMoisture != null ? '${patrol.latestMoisture!.toStringAsFixed(1)}%' : '--',
                  ),
                  _infoCol(
                    'Soil Temp',
                    patrol.latestTemp != null ? '${patrol.latestTemp!.toStringAsFixed(1)}°C' : '--',
                  ),
                  _infoCol(
                    'Next Patrol',
                    patrol.isPatrolling ? 'Active' : _formatCountdown(patrol.secondsUntilNextRun),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoCol(String label, String val) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(label, style: const TextStyle(color: AgriColors.textSecondary, fontSize: 11)),
        const SizedBox(height: 2),
        Text(
          val,
          style: const TextStyle(color: AgriColors.textPrimary, fontSize: 13.5, fontWeight: FontWeight.w700),
        ),
      ],
    );
  }
}

class _SimulatedRoverIcon extends StatelessWidget {
  const _SimulatedRoverIcon();

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        color: AgriColors.lime.withValues(alpha: 0.22),
        border: Border.all(color: AgriColors.lime, width: 2),
        boxShadow: const [
          BoxShadow(color: Color(0x55A7E063), blurRadius: 12, spreadRadius: 2),
        ],
      ),
      child: Center(
        child: Container(
          width: 24,
          height: 18,
          decoration: BoxDecoration(
            color: const Color(0xFF1B8A3A),
            borderRadius: BorderRadius.circular(5),
            border: Border.all(color: Colors.white, width: 1.5),
          ),
          child: const Center(
            child: Icon(Icons.gps_fixed, size: 11, color: Color(0xFF38BDF8)),
          ),
        ),
      ),
    );
  }
}
