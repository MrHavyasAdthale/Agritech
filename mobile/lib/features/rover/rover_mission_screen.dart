import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart' hide Path;

import '../../models/phase1_models.dart';
import '../../services/api_client.dart';

class RoverMissionScreen extends ConsumerStatefulWidget {
  const RoverMissionScreen({super.key, required this.plot});

  final PlotModel plot;

  @override
  ConsumerState<RoverMissionScreen> createState() => _RoverMissionScreenState();
}

class _RoverMissionScreenState extends ConsumerState<RoverMissionScreen> {
  late final TextEditingController _robotIdCtrl;
  final MapController _mapCtrl = MapController();
  late PlotModel _plot;

  Map<String, dynamic>? _mission;
  Map<String, dynamic>? _runResult;
  Map<String, dynamic>? _wokwiStatus;
  LatLng? _roverPos;
  double _roverHeadingRad = 0.0;
  int _sampledAnimatedCount = 0;
  bool _running = false;
  double _zoom = 17.5;
  Timer? _animTimer;

  @override
  void initState() {
    super.initState();
    _plot = widget.plot;
    _roverPos = _cornerPos(_plot);
    final selectedRobot = ref.read(selectedRobotIdProvider);
    final sessionRobot = ref.read(authSessionProvider)?.robotId;
    _robotIdCtrl = TextEditingController(
      text: selectedRobot.isNotEmpty ? selectedRobot : (sessionRobot ?? 'ROV-AGRI-001'),
    );
    _checkWokwi();
  }

  LatLng _cornerPos(PlotModel plot) {
    if (plot.coordinates.isNotEmpty) {
      return LatLng(plot.coordinates.first[1], plot.coordinates.first[0]);
    }
    return LatLng(plot.centroidLat, plot.centroidLon);
  }

  @override
  void dispose() {
    _animTimer?.cancel();
    _robotIdCtrl.dispose();
    super.dispose();
  }

  Future<void> _checkWokwi() async {
    final w = await ref.read(apiClientProvider).fetchLatestWokwi();
    if (mounted) setState(() => _wokwiStatus = w);
  }

  Future<void> _runAcrossField() async {
    final robotId = _robotIdCtrl.text.trim();
    if (robotId.isEmpty) return;
    _animTimer?.cancel();
    setState(() {
      _running = true;
      _sampledAnimatedCount = 0;
    });

    try {
      final res = await ref.read(apiClientProvider).runSimulatedRobotAcrossField(
            plotId: _plot.id,
            robotId: robotId,
          );
      if (!mounted) return;
      final mission = res['mission'] as Map<String, dynamic>;
      final pts = (mission['sample_points'] as List<dynamic>?) ?? [];
      setState(() {
        _runResult = res;
        _mission = mission;
      });

      if (pts.isNotEmpty) {
        int idx = 0;
        _animTimer = Timer.periodic(const Duration(milliseconds: 450), (t) {
          if (!mounted || idx >= pts.length) {
            t.cancel();
            if (mounted) setState(() => _running = false);
            return;
          }
          final pt = pts[idx] as Map<String, dynamic>;
          final nextPos = LatLng((pt['latitude'] as num).toDouble(), (pt['longitude'] as num).toDouble());
          double nextHeading = _roverHeadingRad;
          if (_roverPos != null) {
            final dLat = nextPos.latitude - _roverPos!.latitude;
            final dLon = nextPos.longitude - _roverPos!.longitude;
            if (dLat.abs() > 1e-8 || dLon.abs() > 1e-8) {
              nextHeading = math.atan2(-dLat, dLon);
            }
          }
          setState(() {
            _roverPos = nextPos;
            _roverHeadingRad = nextHeading;
            _sampledAnimatedCount = idx + 1;
          });
          idx += 1;
        });
      } else {
        setState(() => _running = false);
      }
    } catch (_) {
      if (mounted) setState(() => _running = false);
    }
  }

  Future<void> _plan() async {
    final m = await ref.read(apiClientProvider).planRoverMission(_plot.id);
    if (mounted) setState(() => _mission = m);
  }

  Future<void> _cmd(String command) async {
    if (_mission == null) return;
    _animTimer?.cancel();
    final m = await ref.read(apiClientProvider).sendMissionCommand(_mission!['id'] as String, command);
    if (mounted) {
      setState(() {
        _mission = m;
        _running = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final pts = (_mission?['sample_points'] as List<dynamic>?) ?? [];
    final pointOutputs = (_runResult?['point_outputs'] as List<dynamic>?) ?? [];
    final center = LatLng(_plot.centroidLat, _plot.centroidLon);
    final wokwiConnected = (_wokwiStatus?['connected'] as bool?) ?? false;

    return Scaffold(
      appBar: AppBar(
        title: Text('Rover • ${_plot.name}'),
        actions: const [
          Padding(
            padding: EdgeInsets.only(right: 12),
            child: Chip(label: Text('Simulated')),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _robotIdCtrl,
                    readOnly: true,
                    decoration: const InputDecoration(
                      labelText: 'Connected Rover ID (Locked)',
                      prefixIcon: Icon(Icons.precision_manufacturing),
                      suffixIcon: Icon(Icons.lock_outline, size: 18),
                      border: OutlineInputBorder(),
                      isDense: true,
                    ),
                  ),
                ),
                const SizedBox(width: 8),
                ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFFA7E063),
                    foregroundColor: const Color(0xFF080D09),
                    minimumSize: const Size(0, 48),
                  ),
                  icon: const Icon(Icons.play_arrow_rounded),
                  label: Text(_running ? 'Running...' : 'Run Field'),
                  onPressed: _running ? null : _runAcrossField,
                ),
              ],
            ),
          ),
          if (wokwiConnected)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
              child: Align(
                alignment: Alignment.centerLeft,
                child: Chip(
                  avatar: const Icon(Icons.sensors, color: Colors.green, size: 16),
                  label: Text('Wokwi: ${_wokwiStatus?['data']?['soil_moisture'] ?? '--'}%'),
                ),
              ),
            ),
          Expanded(
            flex: 3,
            child: Stack(
              children: [
                FlutterMap(
                  mapController: _mapCtrl,
                  options: MapOptions(
                    initialCenter: center,
                    initialZoom: _zoom,
                  ),
                  children: [
                    TileLayer(
                      urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                      userAgentPackageName: 'com.agrisense.mobile',
                    ),
                    PolygonLayer(
                      polygons: [
                        Polygon(
                          points: _plot.coordinates.map((pt) => LatLng(pt[1], pt[0])).toList(),
                          color: Colors.green.withValues(alpha: 0.22),
                          borderColor: Colors.green.shade800,
                          borderStrokeWidth: 2.5,
                        ),
                      ],
                    ),
                    if (pts.length >= 2)
                      PolylineLayer(
                        polylines: [
                          Polyline(
                            points: pts
                                .map((p) => LatLng((p['latitude'] as num).toDouble(), (p['longitude'] as num).toDouble()))
                                .toList(),
                            color: Colors.blue,
                            strokeWidth: 3,
                          ),
                        ],
                      ),
                    MarkerLayer(
                      markers: [
                        for (var i = 0; i < pts.length; i++)
                          Marker(
                            point: LatLng((pts[i]['latitude'] as num).toDouble(), (pts[i]['longitude'] as num).toDouble()),
                            width: 14,
                            height: 14,
                            child: Icon(
                              Icons.circle,
                              size: 12,
                              color: (i < _sampledAnimatedCount) ? Colors.green : Colors.blueGrey,
                            ),
                          ),
                        if (_roverPos != null)
                          Marker(
                            point: _roverPos!,
                            width: 78,
                            height: 68,
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Transform.rotate(
                                  angle: _roverHeadingRad,
                                  child: CustomPaint(
                                    size: const Size(44, 44),
                                    painter: _Rover4WDPainter(),
                                  ),
                                ),
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 1),
                                  decoration: BoxDecoration(
                                    color: Colors.black87,
                                    borderRadius: BorderRadius.circular(4),
                                  ),
                                  child: Text(
                                    _robotIdCtrl.text.trim(),
                                    style: const TextStyle(color: Colors.white, fontSize: 9, fontWeight: FontWeight.bold),
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                              ],
                            ),
                          ),
                      ],
                    ),
                  ],
                ),
                // Easy Zoom In / Zoom Out buttons
                Positioned(
                  right: 12,
                  bottom: 12,
                  child: Column(
                    children: [
                      FloatingActionButton.small(
                        heroTag: 'zoom_in',
                        onPressed: () {
                          setState(() => _zoom = (_zoom + 1).clamp(3.0, 20.0));
                          _mapCtrl.move(_mapCtrl.camera.center, _zoom);
                        },
                        child: const Icon(Icons.add),
                      ),
                      const SizedBox(height: 6),
                      FloatingActionButton.small(
                        heroTag: 'zoom_out',
                        onPressed: () {
                          setState(() => _zoom = (_zoom - 1).clamp(3.0, 20.0));
                          _mapCtrl.move(_mapCtrl.camera.center, _zoom);
                        },
                        child: const Icon(Icons.remove),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            flex: 2,
            child: ListView(
              padding: const EdgeInsets.all(12),
              children: [
                Text(
                  'Robot: ${_mission?['device_id'] ?? _robotIdCtrl.text} • '
                  'Status: ${_mission?['status'] ?? 'Ready'} • '
                  'Sampled: $_sampledAnimatedCount / ${pts.length}',
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                if (_runResult != null) ...[
                  const SizedBox(height: 6),
                  Text(
                    'Output: ${pointOutputs.length} points sampled | '
                    'Soil Map: ${_runResult!['soil_map_cells']} cells (${_runResult!['soil_map_label']})',
                  ),
                  const SizedBox(height: 6),
                  for (final out in pointOutputs)
                    Text(
                      '  • Pt ${out['point_number']}: moisture=${out['soil_moisture']}%, '
                      'pH=${out['ph']}, temp=${out['soil_temp']}°C',
                      style: const TextStyle(fontSize: 12),
                    ),
                ],
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    ElevatedButton(onPressed: _plan, child: const Text('Plan')),
                    ElevatedButton(onPressed: () => _cmd('start'), child: const Text('Start')),
                    ElevatedButton(onPressed: () => _cmd('pause'), child: const Text('Pause')),
                    ElevatedButton(onPressed: () => _cmd('return_to_dock'), child: const Text('Dock')),
                    ElevatedButton(
                      style: ElevatedButton.styleFrom(backgroundColor: Colors.red, foregroundColor: Colors.white),
                      onPressed: () => _cmd('emergency_stop'),
                      child: const Text('E-STOP'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Rover4WDPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final cx = size.width / 2;
    final cy = size.height / 2;

    // Front ultrasonic HC-SR04 cone
    final conePaint = Paint()..color = const Color(0x5538BDF8);
    final cone = Path()
      ..moveTo(cx + 12, cy)
      ..lineTo(cx + 22, cy - 10)
      ..lineTo(cx + 22, cy + 10)
      ..close();
    canvas.drawPath(cone, conePaint);

    // 4 wheels
    final wheelPaint = Paint()..color = const Color(0xFF0F172A);
    for (final rect in [
      Rect.fromLTWH(cx - 11, cy - 15, 9, 4),
      Rect.fromLTWH(cx + 3, cy - 15, 9, 4),
      Rect.fromLTWH(cx - 11, cy + 11, 9, 4),
      Rect.fromLTWH(cx + 3, cy + 11, 9, 4),
    ]) {
      canvas.drawRRect(RRect.fromRectAndRadius(rect, const Radius.circular(1.5)), wheelPaint);
    }

    // Green 4WD chassis + white outline
    final bodyRect = Rect.fromCenter(center: Offset(cx, cy), width: 24, height: 18);
    canvas.drawRRect(
      RRect.fromRectAndRadius(bodyRect, const Radius.circular(3)),
      Paint()..color = const Color(0xFF16A34A),
    );
    canvas.drawRRect(
      RRect.fromRectAndRadius(bodyRect, const Radius.circular(3)),
      Paint()
        ..color = Colors.white
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.6,
    );

    // Inner ESP32 plate + NEO-6M GPS dome (cyan) + rear soil probe (amber)
    canvas.drawRect(Rect.fromCenter(center: Offset(cx - 1, cy), width: 12, height: 10), Paint()..color = const Color(0xFF1E293B));
    canvas.drawCircle(Offset(cx + 2, cy), 3.2, Paint()..color = const Color(0xFF38BDF8));
    canvas.drawRect(Rect.fromLTWH(cx - 15, cy - 2.5, 4, 5), Paint()..color = const Color(0xFFF59E0B));
    canvas.drawRect(Rect.fromLTWH(cx + 11, cy - 2.5, 2.5, 5), Paint()..color = const Color(0xFFFACC15));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
