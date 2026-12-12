import 'dart:async';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart' hide Path;

import '../services/api_client.dart';
import '../services/rover_scheduler.dart';
import '../theme/agri_theme.dart';

/// Displays the live GPS-synced 3D MuJoCo simulation directly inside the Robot Tracking sheet
/// by streaming frames from `/api/rover/sim3d/frame.jpg` with interactive orbit & follow controls.
class Field3DSimView extends ConsumerStatefulWidget {
  const Field3DSimView({
    super.key,
    required this.plotCoords,
    required this.roverPos,
    required this.trail,
    required this.isPatrolling,
  });

  final List<List<double>> plotCoords;
  final LatLng roverPos;
  final List<LatLng> trail;
  final bool isPatrolling;

  @override
  ConsumerState<Field3DSimView> createState() => _Field3DSimViewState();
}

class _Field3DSimViewState extends ConsumerState<Field3DSimView> {
  Uint8List? _frameBytes;
  String _simState = 'Connecting to 3D MuJoCo...';
  double _azimuth = -90.0;
  double _elevation = -62.0;
  double _distance = 17.5;
  bool _followRover = false;
  bool _busy = false;
  DateTime _lastGpsSync = DateTime.fromMillisecondsSinceEpoch(0);
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _fetchFrame();
    _timer = Timer.periodic(const Duration(milliseconds: 110), (_) => _fetchFrame());
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  String get _baseUrl => AgriApiClient().baseUrl;

  Future<void> _fetchFrame() async {
    if (_busy || !mounted) return;
    _busy = true;
    try {
      final resp = await http
          .get(Uri.parse('$_baseUrl/api/rover/sim3d/frame.jpg'))
          .timeout(const Duration(seconds: 2));
      if (resp.statusCode == 200 && mounted) {
        final hdrState = resp.headers['x-sim-state'];
        final lat = double.tryParse(resp.headers['x-sim-lat'] ?? '');
        final lon = double.tryParse(resp.headers['x-sim-lon'] ?? '');
        if (lat != null && lon != null) {
          final now = DateTime.now();
          if (now.difference(_lastGpsSync).inMilliseconds >= 900) {
            _lastGpsSync = now;
            ref.read(roverSchedulerProvider.notifier).syncLiveGpsFromSim3D(lat, lon);
          }
        }
        setState(() {
          _frameBytes = resp.bodyBytes;
          if (hdrState != null && hdrState.isNotEmpty) {
            _simState = hdrState;
          }
        });
      }
    } catch (_) {
      // Keep last rendered frame if backend is warming up
    } finally {
      _busy = false;
    }
  }

  Future<void> _sendCamera() async {
    try {
      await http.post(
        Uri.parse(
          '$_baseUrl/api/rover/sim3d/camera'
          '?azimuth=${_azimuth.toStringAsFixed(1)}'
          '&elevation=${_elevation.toStringAsFixed(1)}'
          '&distance=${_distance.toStringAsFixed(1)}'
          '&follow_rover=$_followRover',
        ),
      );
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onPanUpdate: (d) {
        _azimuth = (_azimuth - d.delta.dx * 0.45) % 360;
        _elevation = (_elevation - d.delta.dy * 0.35).clamp(-80.0, -10.0);
        _sendCamera();
      },
      child: Container(
        color: AgriColors.canvas,
        child: Stack(
          fit: StackFit.expand,
          children: [
            if (_frameBytes != null)
              Image.memory(
                _frameBytes!,
                gaplessPlayback: true,
                filterQuality: FilterQuality.high,
                fit: BoxFit.cover,
              )
            else
              const Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    CircularProgressIndicator(color: AgriColors.lime),
                    SizedBox(height: 10),
                    Text(
                      'Starting 3D MuJoCo Simulation...',
                      style: TextStyle(color: AgriColors.textSecondary, fontSize: 12),
                    ),
                  ],
                ),
              ),
            Positioned(
              left: 10,
              top: 10,
              right: 10,
              child: Row(
                children: [
                  Expanded(
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: const Color(0xC4080D09),
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(color: AgriColors.borderLime),
                      ),
                      child: Text(
                        _simState,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          color: Color(0xFFA7E063),
                          fontSize: 10.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  InkWell(
                    onTap: () {
                      setState(() {
                        _followRover = !_followRover;
                        if (_followRover) {
                          _elevation = -30.0;
                          _distance = 11.0;
                        } else {
                          _azimuth = -90.0;
                          _elevation = -62.0;
                          _distance = 17.5;
                        }
                      });
                      _sendCamera();
                    },
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                      decoration: BoxDecoration(
                        color: _followRover ? const Color(0xFFA7E063) : const Color(0xD8080D09),
                        borderRadius: BorderRadius.circular(999),
                        border: Border.all(color: const Color(0xFFA7E063)),
                      ),
                      child: Text(
                        _followRover ? 'Follow Rover' : 'Top Field View',
                        style: TextStyle(
                          color: _followRover ? const Color(0xFF080D09) : const Color(0xFFA7E063),
                          fontSize: 10.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
            Positioned(
              right: 10,
              bottom: 10,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  FloatingActionButton.small(
                    heroTag: 'sim3d_zoom_in',
                    backgroundColor: const Color(0xD8121C14),
                    foregroundColor: const Color(0xFFA7E063),
                    onPressed: () {
                      _distance = (_distance - 2.0).clamp(6.0, 26.0);
                      _sendCamera();
                    },
                    child: const Icon(Icons.add, size: 18),
                  ),
                  const SizedBox(width: 6),
                  FloatingActionButton.small(
                    heroTag: 'sim3d_zoom_out',
                    backgroundColor: const Color(0xD8121C14),
                    foregroundColor: Colors.white,
                    onPressed: () {
                      _distance = (_distance + 2.0).clamp(6.0, 26.0);
                      _sendCamera();
                    },
                    child: const Icon(Icons.remove, size: 18),
                  ),
                ],
              ),
            ),
            Positioned(
              left: 10,
              bottom: 10,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                decoration: BoxDecoration(
                  color: const Color(0xB8080D09),
                  borderRadius: BorderRadius.circular(999),
                ),
                child: const Text(
                  'MuJoCo 3D Engine  •  Drag to orbit',
                  style: TextStyle(color: Colors.white70, fontSize: 10),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
