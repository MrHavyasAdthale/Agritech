import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import '../../models/phase1_models.dart';
import '../../services/api_client.dart';
import '../../services/app_persistence.dart';
import '../../services/live_location.dart';
import '../../theme/agri_theme.dart';

class FarmSetupScreen extends ConsumerStatefulWidget {
  const FarmSetupScreen({super.key});

  @override
  ConsumerState<FarmSetupScreen> createState() => _FarmSetupScreenState();
}

class _FarmSetupScreenState extends ConsumerState<FarmSetupScreen> {
  final MapController _mapCtrl = MapController();
  late final TextEditingController _robotIdCtrl;
  final TextEditingController _plotNameCtrl = TextEditingController();
  final TextEditingController _latCtrl = TextEditingController(text: '16.506500');
  final TextEditingController _lonCtrl = TextEditingController(text: '80.648000');

  PlotModel? _selectedPlot;
  bool _seededFromPlots = false;
  bool _drawCornersMode = true;
  bool _satelliteMode = true;
  bool _locating = false;
  int _userMarkedCorners = 0;
  double _mapZoom = 17.5;
  final List<LatLng> _drawnCorners = [];
  LatLng _selectedCenter = const LatLng(16.5065, 80.6480);
  LatLng? _liveUserPos;
  double? _accuracyM;
  StreamSubscription<(LatLng, double)>? _gpsSub;
  NearbyFieldResult? _nearbyField;
  String _locationStatus = 'Detecting your live location & nearby field...';
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _robotIdCtrl = TextEditingController(text: ref.read(selectedRobotIdProvider));
    WidgetsBinding.instance.addPostFrameCallback((_) => _detectLiveLocationAndField());
  }

  Future<void> _detectLiveLocationAndField() async {
    if (_locating) return;
    setState(() {
      _locating = true;
      _locationStatus = 'Getting your live GPS location...';
    });

    final userPos = await fetchLiveUserLocation();
    if (!mounted) return;

    if (userPos == null) {
      setState(() {
        _locating = false;
        _locationStatus = 'Live GPS unavailable — tap the map to set your land.';
      });
      return;
    }

    _accuracyM = lastLocationAccuracy;
    // Keep the blue marker following the phone's GPS live.
    _gpsSub ??= watchLiveUserLocation().listen((fix) {
      if (!mounted) return;
      setState(() {
        _liveUserPos = fix.$1;
        _accuracyM = fix.$2;
      });
    }, onError: (_) {});
    setState(() {
      _liveUserPos = userPos;
      _selectedCenter = userPos;
      _latCtrl.text = userPos.latitude.toStringAsFixed(6);
      _lonCtrl.text = userPos.longitude.toStringAsFixed(6);
      _locationStatus = 'Live location found! Searching nearby fields...';
    });

    try {
      _mapCtrl.move(userPos, 17.5);
    } catch (_) {}

    final field = await findNearestField(userPos);
    final placeLabel = field == null ? await reverseGeocodeLabel(userPos) : null;
    if (!mounted) return;

    setState(() {
      _locating = false;
      _nearbyField = field;
      if (field != null) {
        _selectedCenter = field.center;
        _latCtrl.text = field.center.latitude.toStringAsFixed(6);
        _lonCtrl.text = field.center.longitude.toStringAsFixed(6);
        _drawnCorners
          ..clear()
          ..addAll(field.polygon);
        _locationStatus = 'Detected nearby field: ${field.name}${_accText()}';
      } else if (placeLabel != null && placeLabel.isNotEmpty) {
        _locationStatus = 'You are at: $placeLabel (${userPos.latitude.toStringAsFixed(6)}, ${userPos.longitude.toStringAsFixed(6)})${_accText()}';
      } else {
        _locationStatus = 'Live GPS locked (${userPos.latitude.toStringAsFixed(6)}, ${userPos.longitude.toStringAsFixed(6)})${_accText()}';
      }
    });

    if (field != null) {
      try {
        _mapCtrl.move(field.center, 17.5);
      } catch (_) {}
    }
  }

  String _accText() => _accuracyM == null
      ? ' · approximate (turn on GPS / precise location)'
      : ' · GPS accuracy ±${_accuracyM!.round()} m';

  @override
  void dispose() {
    _gpsSub?.cancel();
    _robotIdCtrl.dispose();
    _plotNameCtrl.dispose();
    _latCtrl.dispose();
    _lonCtrl.dispose();
    super.dispose();
  }

  void _syncSelectedPlot(PlotModel plot) {
    _selectedPlot = plot;
    if (_liveUserPos == null) {
      _selectedCenter = LatLng(plot.centroidLat, plot.centroidLon);
      _latCtrl.text = plot.centroidLat.toStringAsFixed(6);
      _lonCtrl.text = plot.centroidLon.toStringAsFixed(6);
    }
  }

  List<LatLng> _orderedCorners(List<LatLng> pts) {
    if (pts.length < 3) return pts;
    final cLat = pts.map((p) => p.latitude).reduce((a, b) => a + b) / pts.length;
    final cLon = pts.map((p) => p.longitude).reduce((a, b) => a + b) / pts.length;
    final sorted = List<LatLng>.from(pts)
      ..sort((a, b) => math.atan2(a.latitude - cLat, a.longitude - cLon)
          .compareTo(math.atan2(b.latitude - cLat, b.longitude - cLon)));
    return sorted;
  }

  void _onMapTap(LatLng point) {
    setState(() {
      _error = null;
      if (_drawCornersMode) {
        if (_userMarkedCorners == 0) {
          _drawnCorners.clear();
        }
        _drawnCorners.add(point);
        _userMarkedCorners++;
        final cLat = _drawnCorners.map((p) => p.latitude).reduce((a, b) => a + b) / _drawnCorners.length;
        final cLon = _drawnCorners.map((p) => p.longitude).reduce((a, b) => a + b) / _drawnCorners.length;
        _selectedCenter = LatLng(cLat, cLon);
        _latCtrl.text = cLat.toStringAsFixed(6);
        _lonCtrl.text = cLon.toStringAsFixed(6);
      } else {
        _selectedCenter = point;
        _latCtrl.text = point.latitude.toStringAsFixed(6);
        _lonCtrl.text = point.longitude.toStringAsFixed(6);
      }
    });
  }

  Future<void> _saveAndContinue() async {
    final robotId = _robotIdCtrl.text.trim();
    if (robotId.isEmpty) {
      setState(() => _error = 'Please enter a Rover ID (e.g. ROV-AGRI-001).');
      return;
    }
    final plotName = _plotNameCtrl.text.trim();
    if (plotName.isEmpty) {
      setState(() => _error = 'Please enter a Plot Name.');
      return;
    }
    if (_selectedPlot == null || _userMarkedCorners < 3 || _drawnCorners.length < 3) {
      setState(() => _error = 'Please mark at least 3 corner points of your plot on the map ($_userMarkedCorners/3 marked) before continuing.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });

    try {
      ref.read(selectedRobotIdProvider.notifier).state = robotId;
      final api = ref.read(apiClientProvider);

      if (_selectedPlot != null) {
        ref.read(configuredPlotIdProvider.notifier).state = _selectedPlot!.id;
        final lat = double.tryParse(_latCtrl.text.trim()) ?? _selectedCenter.latitude;
        final lon = double.tryParse(_lonCtrl.text.trim()) ?? _selectedCenter.longitude;

        var updated = await api.updatePlotLandmark(
          plotId: _selectedPlot!.id,
          lat: lat,
          lon: lon,
          name: plotName,
        );

        if (_drawnCorners.length >= 3) {
          final ordered = _orderedCorners(_drawnCorners);
          final coords = ordered.map((p) => [p.longitude, p.latitude]).toList();
          updated = await api.updatePlotPolygon(plotId: _selectedPlot!.id, coordinates: coords);
        }

        try {
          await http.post(
            Uri.parse('${api.baseUrl}/api/rover/sim3d/configure'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'plot_name': updated.name,
              'coordinates': updated.coordinates,
            }),
          );
        } catch (_) {}

        ref.invalidate(plotsProvider);
        await ref.read(plotsProvider.future);
      }

      if (mounted) {
        final session = ref.read(authSessionProvider);
        if (session != null && _selectedPlot != null) {
          try {
            await api.saveUserSetup(
              accessToken: session.accessToken,
              plotId: _selectedPlot!.id,
              robotId: robotId,
            );
          } catch (_) {}
        }
        await AppPersistence.saveSetup(
          setupDone: true,
          robotId: robotId,
          plotId: _selectedPlot?.id,
        );
        ref.read(farmSetupDoneProvider.notifier).state = true;
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final plotsAsync = ref.watch(plotsProvider);

    return Scaffold(
      backgroundColor: AgriColors.canvas,
      body: AgriAtmosphericBackground(
        showContourLines: true,
        child: SafeArea(
          child: plotsAsync.when(
            loading: () => const Center(child: CircularProgressIndicator(color: AgriColors.lime)),
            error: (err, _) => Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: AgriGlassCard(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text('Unable to load plots: $err', style: const TextStyle(color: AgriColors.textSecondary)),
                      const SizedBox(height: 12),
                      ElevatedButton(
                        onPressed: () => ref.read(farmSetupDoneProvider.notifier).state = true,
                        child: const Text('Continue to Dashboard'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
            data: (plots) {
              if (!_seededFromPlots && plots.isNotEmpty) {
                _seededFromPlots = true;
                _syncSelectedPlot(plots.first);
              }

              return SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(18, 12, 18, 28),
                child: Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 580),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        const Row(
                          children: [
                            AgriBrandWordmark(fontSize: 20),
                          ],
                        ),
                        const SizedBox(height: 10),
                        const Align(
                          alignment: Alignment.centerLeft,
                          child: AgriPillBadge(
                            label: 'FARM & ROVER CONFIGURATION',
                            icon: Icons.tune,
                          ),
                        ),
                        const SizedBox(height: 10),
                        const Text.rich(
                          TextSpan(
                            style: TextStyle(
                              fontSize: 24,
                              fontWeight: FontWeight.w700,
                              height: 1.2,
                              color: AgriColors.textPrimary,
                            ),
                            children: [
                              TextSpan(text: 'Configure Your '),
                              TextSpan(
                                text: 'Rover & Land.',
                                style: TextStyle(color: AgriColors.lime),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 6),
                        const Text(
                          'Enter your Rover ID, name your plot, and set your land location on the map before launching.',
                          style: TextStyle(color: AgriColors.textSecondary, fontSize: 13),
                        ),
                        const SizedBox(height: 18),

                        // 1. Rover ID
                        AgriGlassCard(
                          glow: true,
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const AgriPillBadge(
                                label: '1. ROVER ID',
                                icon: Icons.precision_manufacturing_outlined,
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _robotIdCtrl,
                                decoration: const InputDecoration(
                                  labelText: 'Rover ID (e.g. ROV-AGRI-001)',
                                  prefixIcon: Icon(Icons.smart_toy_outlined),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 14),

                        // 2. Plot Naming
                        AgriGlassCard(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const AgriPillBadge(
                                label: '2. PLOT NAMING',
                                icon: Icons.edit_location_alt_outlined,
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _plotNameCtrl,
                                decoration: const InputDecoration(
                                  labelText: 'Plot Name',
                                  hintText: 'Enter your plot name (e.g. My Farm Plot)',
                                  prefixIcon: Icon(Icons.badge_outlined),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 14),

                        // 3. Set the Land
                        AgriGlassCard(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Wrap(
                                spacing: 8,
                                runSpacing: 8,
                                crossAxisAlignment: WrapCrossAlignment.center,
                                children: [
                                  const AgriPillBadge(
                                    label: '3. SET THE LAND',
                                    icon: Icons.map_outlined,
                                  ),
                                  OutlinedButton.icon(
                                    icon: Icon(_locating ? Icons.hourglass_top : Icons.my_location, size: 15),
                                    label: Text(_locating ? 'Locating...' : 'Live GPS', style: const TextStyle(fontSize: 12)),
                                    onPressed: _locating ? null : _detectLiveLocationAndField,
                                  ),
                                  OutlinedButton.icon(
                                    icon: Icon(_satelliteMode ? Icons.map : Icons.satellite_alt, size: 15),
                                    label: Text(_satelliteMode ? 'Street' : 'Satellite', style: const TextStyle(fontSize: 12)),
                                    onPressed: () => setState(() => _satelliteMode = !_satelliteMode),
                                  ),
                                  OutlinedButton.icon(
                                    icon: Icon(_drawCornersMode ? Icons.check : Icons.polyline, size: 15),
                                    label: Text(
                                      _drawCornersMode ? 'Corners (${_drawnCorners.length})' : 'Draw Corners',
                                      style: const TextStyle(fontSize: 12),
                                    ),
                                    onPressed: () {
                                      setState(() {
                                        _drawCornersMode = !_drawCornersMode;
                                        if (_drawCornersMode) {
                                          _drawnCorners.clear();
                                          _userMarkedCorners = 0;
                                        }
                                      });
                                    },
                                  ),
                                ],
                              ),
                              const SizedBox(height: 8),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
                                decoration: BoxDecoration(
                                  color: AgriColors.lime.withValues(alpha: 0.12),
                                  borderRadius: BorderRadius.circular(10),
                                  border: Border.all(color: AgriColors.borderLime),
                                ),
                                child: Row(
                                  children: [
                                    Icon(
                                      _nearbyField != null ? Icons.agriculture : Icons.gps_fixed,
                                      size: 15,
                                      color: AgriColors.lime,
                                    ),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        _locationStatus,
                                        style: const TextStyle(color: AgriColors.textPrimary, fontSize: 12, fontWeight: FontWeight.w600),
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              const SizedBox(height: 10),
                              ClipRRect(
                                borderRadius: BorderRadius.circular(14),
                                child: SizedBox(
                                  height: 290,
                                  child: Stack(
                                    children: [
                                      FlutterMap(
                                        mapController: _mapCtrl,
                                        options: MapOptions(
                                          initialCenter: _selectedCenter,
                                          initialZoom: _mapZoom,
                                          maxZoom: 20.0,
                                          onTap: (_, latLng) => _onMapTap(latLng),
                                        ),
                                        children: [
                                          TileLayer(
                                            urlTemplate: _satelliteMode
                                                ? 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}'
                                                : 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
                                            maxNativeZoom: _satelliteMode ? 20 : 19,
                                            userAgentPackageName: 'com.agrisense.mobile',
                                          ),
                                          PolygonLayer(
                                            polygons: [
                                              if (_selectedPlot != null && _drawnCorners.length < 3)
                                                Polygon(
                                                  points: [
                                                    LatLng(_selectedCenter.latitude - 0.00045, _selectedCenter.longitude - 0.00045),
                                                    LatLng(_selectedCenter.latitude - 0.00045, _selectedCenter.longitude + 0.00045),
                                                    LatLng(_selectedCenter.latitude + 0.00045, _selectedCenter.longitude + 0.00045),
                                                    LatLng(_selectedCenter.latitude + 0.00045, _selectedCenter.longitude - 0.00045),
                                                  ],
                                                  color: AgriColors.lime.withValues(alpha: 0.24),
                                                  borderColor: AgriColors.lime,
                                                  borderStrokeWidth: 2.5,
                                                ),
                                              if (_drawnCorners.length >= 3)
                                                Polygon(
                                                  points: _orderedCorners(_drawnCorners),
                                                  color: AgriColors.lime.withValues(alpha: 0.26),
                                                  borderColor: AgriColors.lime,
                                                  borderStrokeWidth: 2.5,
                                                ),
                                            ],
                                          ),
                                          MarkerLayer(
                                            markers: [
                                              if (_liveUserPos != null)
                                                Marker(
                                                  point: _liveUserPos!,
                                                  width: 34,
                                                  height: 34,
                                                  child: Container(
                                                    decoration: BoxDecoration(
                                                      shape: BoxShape.circle,
                                                      color: const Color(0xFF38BDF8).withValues(alpha: 0.28),
                                                      border: Border.all(color: const Color(0xFF38BDF8), width: 2.5),
                                                    ),
                                                    child: const Center(
                                                      child: Icon(Icons.person_pin_circle, color: Color(0xFF38BDF8), size: 18),
                                                    ),
                                                  ),
                                                ),
                                              Marker(
                                                point: _selectedCenter,
                                                width: 38,
                                                height: 38,
                                                child: const Icon(Icons.location_on, color: AgriColors.lime, size: 34),
                                              ),
                                              if (_drawCornersMode)
                                                ..._drawnCorners.map(
                                                  (pt) => Marker(
                                                    point: pt,
                                                    width: 16,
                                                    height: 16,
                                                    child: Container(
                                                      decoration: BoxDecoration(
                                                        color: AgriColors.gold,
                                                        shape: BoxShape.circle,
                                                        border: Border.all(color: AgriColors.canvas, width: 2),
                                                      ),
                                                    ),
                                                  ),
                                                ),
                                            ],
                                          ),
                                        ],
                                      ),
                                      Positioned(
                                        right: 10,
                                        bottom: 10,
                                        child: Column(
                                          children: [
                                            FloatingActionButton.small(
                                              heroTag: 'setup_zoom_in',
                                              backgroundColor: AgriColors.surfaceElevated,
                                              foregroundColor: AgriColors.lime,
                                              onPressed: () {
                                                setState(() => _mapZoom = (_mapZoom + 0.8).clamp(12.0, 20.0));
                                                _mapCtrl.move(_selectedCenter, _mapZoom);
                                              },
                                              child: const Icon(Icons.add),
                                            ),
                                            const SizedBox(height: 6),
                                            FloatingActionButton.small(
                                              heroTag: 'setup_zoom_out',
                                              backgroundColor: AgriColors.surfaceElevated,
                                              foregroundColor: AgriColors.textPrimary,
                                              onPressed: () {
                                                setState(() => _mapZoom = (_mapZoom - 0.8).clamp(12.0, 20.0));
                                                _mapCtrl.move(_selectedCenter, _mapZoom);
                                              },
                                              child: const Icon(Icons.remove),
                                            ),
                                          ],
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                              const SizedBox(height: 12),
                              Row(
                                children: [
                                  Expanded(
                                    child: TextField(
                                      controller: _latCtrl,
                                      keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                                      decoration: const InputDecoration(labelText: 'Latitude'),
                                    ),
                                  ),
                                  const SizedBox(width: 10),
                                  Expanded(
                                    child: TextField(
                                      controller: _lonCtrl,
                                      keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                                      decoration: const InputDecoration(labelText: 'Longitude'),
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                        if (_error != null) ...[
                          const SizedBox(height: 12),
                          Text(
                            _error!,
                            style: const TextStyle(color: AgriColors.danger, fontWeight: FontWeight.w600),
                          ),
                        ],
                        const SizedBox(height: 18),
                        ElevatedButton(
                          style: ElevatedButton.styleFrom(
                            minimumSize: const Size.fromHeight(52),
                            backgroundColor: (_userMarkedCorners >= 3 && _drawnCorners.length >= 3)
                                ? AgriColors.lime
                                : AgriColors.surfaceElevated,
                            foregroundColor: (_userMarkedCorners >= 3 && _drawnCorners.length >= 3)
                                ? AgriColors.canvas
                                : AgriColors.textSecondary,
                          ),
                          onPressed: _saving ? null : _saveAndContinue,
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              const Icon(Icons.check_circle_outline, size: 20),
                              const SizedBox(width: 8),
                              Text(
                                _saving
                                    ? 'Saving Land & Rover...'
                                    : ((_userMarkedCorners >= 3 && _drawnCorners.length >= 3)
                                        ? 'Save Land & Enter Dashboard'
                                        : 'Mark 3+ Corner Points ($_userMarkedCorners/3)'),
                              ),
                              const SizedBox(width: 8),
                              const Icon(Icons.arrow_forward_rounded, size: 18),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              );
            },
          ),
        ),
      ),
    );
  }
}
