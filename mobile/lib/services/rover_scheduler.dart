import 'dart:async';
import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import 'api_client.dart';
import 'app_persistence.dart';

class RoverPatrolState {
  const RoverPatrolState({
    this.isPatrolling = false,
    this.robotId = 'ROV-AGRI-001',
    this.currentPlotName = 'Initializing...',
    this.currentPlotId,
    this.roverLat,
    this.roverLon,
    this.activePlotCoords = const [],
    this.recentPath = const [],
    this.totalPointsCollected = 0,
    this.lastUpdated,
    this.secondsUntilNextRun = 900,
    this.statusText = 'Preparing 15-min patrol...',
    this.latestMoisture,
    this.latestTemp,
    this.latestPh,
    this.recommendations = const [],
  });

  final bool isPatrolling;
  final String robotId;
  final String currentPlotName;
  final String? currentPlotId;
  final double? roverLat;
  final double? roverLon;
  final List<List<double>> activePlotCoords;
  final List<LatLng> recentPath;
  final int totalPointsCollected;
  final DateTime? lastUpdated;
  final int secondsUntilNextRun;
  final String statusText;
  final double? latestMoisture;
  final double? latestTemp;
  final double? latestPh;
  final List<Map<String, String>> recommendations;

  RoverPatrolState copyWith({
    bool? isPatrolling,
    String? robotId,
    String? currentPlotName,
    String? currentPlotId,
    double? roverLat,
    double? roverLon,
    List<List<double>>? activePlotCoords,
    List<LatLng>? recentPath,
    int? totalPointsCollected,
    DateTime? lastUpdated,
    int? secondsUntilNextRun,
    String? statusText,
    double? latestMoisture,
    double? latestTemp,
    double? latestPh,
    List<Map<String, String>>? recommendations,
  }) {
    return RoverPatrolState(
      isPatrolling: isPatrolling ?? this.isPatrolling,
      robotId: robotId ?? this.robotId,
      currentPlotName: currentPlotName ?? this.currentPlotName,
      currentPlotId: currentPlotId ?? this.currentPlotId,
      roverLat: roverLat ?? this.roverLat,
      roverLon: roverLon ?? this.roverLon,
      activePlotCoords: activePlotCoords ?? this.activePlotCoords,
      recentPath: recentPath ?? this.recentPath,
      totalPointsCollected: totalPointsCollected ?? this.totalPointsCollected,
      lastUpdated: lastUpdated ?? this.lastUpdated,
      secondsUntilNextRun: secondsUntilNextRun ?? this.secondsUntilNextRun,
      statusText: statusText ?? this.statusText,
      latestMoisture: latestMoisture ?? this.latestMoisture,
      latestTemp: latestTemp ?? this.latestTemp,
      latestPh: latestPh ?? this.latestPh,
      recommendations: recommendations ?? this.recommendations,
    );
  }
}

class RoverSchedulerNotifier extends StateNotifier<RoverPatrolState> {
  RoverSchedulerNotifier(this._ref) : super(const RoverPatrolState());

  final Ref _ref;
  static const int _intervalSeconds = 15 * 60; // 15 minutes
  Timer? _tickTimer;
  bool _started = false;
  bool _disposed = false;

  void startIfNeeded() {
    if (_started) return;
    _started = true;
    final robotId = _ref.read(selectedRobotIdProvider);
    state = state.copyWith(robotId: robotId);
    unawaited(_restoreStoredRoverData());

    // Run an immediate patrol in the user's configured field, then repeat every 15 minutes
    unawaited(_runWholeFarmPatrol());
    _tickTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_disposed) return;
      if (state.isPatrolling) return;
      final next = state.secondsUntilNextRun - 1;
      if (next <= 0) {
        unawaited(_runWholeFarmPatrol());
      } else {
        state = state.copyWith(secondsUntilNextRun: next);
      }
    });
  }

  void syncLiveGpsFromSim3D(double lat, double lon) {
    if (_disposed) return;
    final pt = LatLng(lat, lon);
    final updatedTrail = List<LatLng>.from(state.recentPath);
    if (updatedTrail.isEmpty ||
        (updatedTrail.last.latitude - lat).abs() > 0.000003 ||
        (updatedTrail.last.longitude - lon).abs() > 0.000003) {
      updatedTrail.add(pt);
      if (updatedTrail.length > 60) {
        updatedTrail.removeAt(0);
      }
    }
    state = state.copyWith(
      roverLat: lat,
      roverLon: lon,
      recentPath: updatedTrail,
    );
  }

  List<Map<String, String>> _parseRecs(dynamic raw) {
    if (raw is! List) return const [];
    return raw
        .whereType<Map>()
        .map((m) => m.map((k, v) => MapEntry(k.toString(), v?.toString() ?? '')))
        .toList();
  }

  Future<void> _restoreStoredRoverData() async {
    try {
      final cached = await AppPersistence.loadRoverPatrol();
      if (!_disposed && cached != null) {
        final rawPath = cached['recent_path'] as List<dynamic>? ?? const [];
        final trail = rawPath
            .whereType<List>()
            .where((p) => p.length >= 2)
            .map((p) => LatLng((p[0] as num).toDouble(), (p[1] as num).toDouble()))
            .toList();
        state = state.copyWith(
          robotId: cached['robot_id'] as String? ?? state.robotId,
          currentPlotId: cached['current_plot_id'] as String?,
          currentPlotName: cached['current_plot_name'] as String? ?? state.currentPlotName,
          roverLat: (cached['rover_lat'] as num?)?.toDouble(),
          roverLon: (cached['rover_lon'] as num?)?.toDouble(),
          totalPointsCollected: (cached['total_points_collected'] as num?)?.toInt() ?? 0,
          latestMoisture: (cached['latest_moisture'] as num?)?.toDouble(),
          latestTemp: (cached['latest_temp'] as num?)?.toDouble(),
          latestPh: (cached['latest_ph'] as num?)?.toDouble(),
          lastUpdated: cached['last_updated'] != null
              ? DateTime.tryParse(cached['last_updated'].toString())
              : null,
          recentPath: trail,
          recommendations: _parseRecs(cached['recommendations']),
        );
      }
      final plotId = _ref.read(configuredPlotIdProvider);
      if (plotId != null && plotId.isNotEmpty) {
        final summary = await _ref.read(apiClientProvider).fetchRoverSummary(plotId);
        if (!_disposed && summary['has_data'] == true) {
          final rawPath = summary['recent_path'] as List<dynamic>? ?? const [];
          final trail = rawPath
              .whereType<List>()
              .where((p) => p.length >= 2)
              .map((p) => LatLng((p[0] as num).toDouble(), (p[1] as num).toDouble()))
              .toList();
          state = state.copyWith(
            currentPlotId: summary['plot_id'] as String?,
            currentPlotName: summary['plot_name'] as String? ?? state.currentPlotName,
            roverLat: (summary['rover_lat'] as num?)?.toDouble() ?? state.roverLat,
            roverLon: (summary['rover_lon'] as num?)?.toDouble() ?? state.roverLon,
            totalPointsCollected: (summary['total_points_collected'] as num?)?.toInt() ?? state.totalPointsCollected,
            latestMoisture: (summary['latest_moisture'] as num?)?.toDouble() ?? state.latestMoisture,
            latestTemp: (summary['latest_temp'] as num?)?.toDouble() ?? state.latestTemp,
            latestPh: (summary['latest_ph'] as num?)?.toDouble() ?? state.latestPh,
            lastUpdated: summary['last_updated'] != null
                ? DateTime.tryParse(summary['last_updated'].toString())
                : state.lastUpdated,
            recentPath: trail.isNotEmpty ? trail : state.recentPath,
            recommendations: _parseRecs(summary['recommendations']),
          );
          await _persistCurrentState();
        }
      }
    } catch (_) {}
  }

  Future<void> _persistCurrentState() async {
    try {
      await AppPersistence.saveRoverPatrol({
        'robot_id': state.robotId,
        'current_plot_id': state.currentPlotId,
        'current_plot_name': state.currentPlotName,
        'rover_lat': state.roverLat,
        'rover_lon': state.roverLon,
        'total_points_collected': state.totalPointsCollected,
        'latest_moisture': state.latestMoisture,
        'latest_temp': state.latestTemp,
        'latest_ph': state.latestPh,
        'last_updated': state.lastUpdated?.toIso8601String(),
        'recent_path': state.recentPath.map((p) => [p.latitude, p.longitude]).toList(),
        'recommendations': state.recommendations,
      });
    } catch (_) {}
  }

  Future<void> _runWholeFarmPatrol() async {
    if (_disposed || state.isPatrolling) return;
    final api = _ref.read(apiClientProvider);
    final robotId = _ref.read(selectedRobotIdProvider);

    state = state.copyWith(
      isPatrolling: true,
      robotId: robotId,
      statusText: 'Starting field patrol...',
    );

    var collected = 0;
    try {
      final allPlots = await api.fetchPlots();
      final configuredPlotId = _ref.read(configuredPlotIdProvider);
      final plots = configuredPlotId != null
          ? allPlots.where((p) => p.id == configuredPlotId).toList()
          : allPlots;

      for (final plot in plots) {
        if (_disposed) return;
        final startLat = plot.coordinates.isNotEmpty ? plot.coordinates.first[1] : plot.centroidLat;
        final startLon = plot.coordinates.isNotEmpty ? plot.coordinates.first[0] : plot.centroidLon;

        state = state.copyWith(
          currentPlotName: plot.name,
          currentPlotId: plot.id,
          roverLat: startLat,
          roverLon: startLon,
          activePlotCoords: plot.coordinates,
          recentPath: [LatLng(startLat, startLon)],
          statusText: 'Deploying in ${plot.name}',
        );

        // Sync the 3D MuJoCo simulation arena to this exact GPS plot polygon
        try {
          await http.post(
            Uri.parse('${api.baseUrl}/api/rover/sim3d/configure'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({
              'plot_name': plot.name,
              'coordinates': plot.coordinates,
            }),
          );
        } catch (_) {}

        try {
          final res = await api.runSimulatedRobotAcrossField(
            plotId: plot.id,
            robotId: robotId,
            pattern: 'free',
          );
          final mission = res['mission'] as Map<String, dynamic>?;
          final pts = (mission?['sample_points'] as List<dynamic>?) ?? [];
          final outputs = (res['point_outputs'] as List<dynamic>?) ?? [];
          final trail = <LatLng>[LatLng(startLat, startLon)];

          var prevLat = startLat;
          var prevLon = startLon;

          for (var idx = 0; idx < pts.length; idx++) {
            if (_disposed) return;
            final p = pts[idx];
            final targetLat = (p['latitude'] as num).toDouble();
            final targetLon = (p['longitude'] as num).toDouble();

            // Smooth brisk interpolation between waypoints (6 steps x 140ms = ~0.84s per segment)
            const steps = 6;
            for (var s = 1; s <= steps; s++) {
              if (_disposed) return;
              final t = s / steps;
              final curLat = prevLat + (targetLat - prevLat) * t;
              final curLon = prevLon + (targetLon - prevLon) * t;
              state = state.copyWith(
                roverLat: curLat,
                roverLon: curLon,
                recentPath: [...trail, LatLng(curLat, curLon)],
                statusText: 'Scouting ${plot.name}',
              );
              await Future<void>.delayed(const Duration(milliseconds: 140));
            }

            trail.add(LatLng(targetLat, targetLon));
            collected += 1;
            prevLat = targetLat;
            prevLon = targetLon;

            final out = idx < outputs.length ? outputs[idx] as Map<String, dynamic> : null;
            state = state.copyWith(
              roverLat: targetLat,
              roverLon: targetLon,
              recentPath: List<LatLng>.from(trail),
              totalPointsCollected: collected,
              latestMoisture: (out?['soil_moisture'] as num?)?.toDouble(),
              latestTemp: (out?['soil_temp'] as num?)?.toDouble(),
              latestPh: (out?['ph'] as num?)?.toDouble(),
              statusText: 'Collected sample #$collected in ${plot.name}',
            );
          }
        } catch (_) {
          // Keep patrolling even if one request fails
        }
      }

      if (_disposed) return;
      _ref.invalidate(plotsProvider);
      List<Map<String, String>> latestRecs = state.recommendations;
      if (state.currentPlotId != null) {
        try {
          final summary = await api.fetchRoverSummary(state.currentPlotId!);
          latestRecs = _parseRecs(summary['recommendations']);
        } catch (_) {}
      }
      state = state.copyWith(
        isPatrolling: false,
        lastUpdated: DateTime.now(),
        secondsUntilNextRun: _intervalSeconds,
        statusText: 'Field data updated',
        recommendations: latestRecs,
      );
      await _persistCurrentState();
    } catch (_) {
      if (_disposed) return;
      state = state.copyWith(
        isPatrolling: false,
        secondsUntilNextRun: _intervalSeconds,
        statusText: 'Waiting for next 15-min patrol',
      );
    }
  }

  @override
  void dispose() {
    _disposed = true;
    _tickTimer?.cancel();
    super.dispose();
  }
}

final roverSchedulerProvider =
    StateNotifierProvider<RoverSchedulerNotifier, RoverPatrolState>((ref) {
  return RoverSchedulerNotifier(ref);
});
