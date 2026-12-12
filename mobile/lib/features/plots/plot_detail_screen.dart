import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:latlong2/latlong.dart';

import '../../models/phase1_models.dart';
import '../../models/phase2_models.dart';
import '../../models/phase4_models.dart';
import '../../services/api_client.dart';
import '../../theme/agri_theme.dart';

class PlotDetailScreen extends ConsumerStatefulWidget {
  const PlotDetailScreen({super.key, required this.plot});

  final PlotModel plot;

  @override
  ConsumerState<PlotDetailScreen> createState() => _PlotDetailScreenState();
}

class _PlotDetailScreenState extends ConsumerState<PlotDetailScreen> {
  @override
  Widget build(BuildContext context) {
    final api = ref.read(apiClientProvider);

    return DefaultTabController(
      length: 4,
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.plot.name),
          bottom: const TabBar(
            isScrollable: true,
            tabs: [
              Tab(icon: Icon(Icons.sensors), text: 'Live'),
              Tab(icon: Icon(Icons.water_drop), text: 'Advice'),
              Tab(icon: Icon(Icons.eco), text: 'Crops'),
              Tab(icon: Icon(Icons.satellite_alt), text: 'Satellite'),
            ],
          ),
        ),
        body: Column(
          children: [
            FutureBuilder<WeatherModel>(
              future: api.fetchWeather(widget.plot.id),
              builder: (context, snap) {
                if (!snap.hasData) return const SizedBox.shrink();
                final w = snap.data!;
                return Card(
                  margin: const EdgeInsets.all(12),
                  child: ListTile(
                    leading: const Icon(Icons.wb_sunny_outlined),
                    title: Text('Weather: ${w.temperatureC ?? "--"} °C • Humidity ${w.humidityPct ?? "--"}%'),
                    subtitle: Text(
                      'Rain: ${w.precipitationMm ?? 0} mm • Updated: ${w.lastUpdated}'
                      '${w.isCachedFallback ? " (Cached)" : ""}',
                    ),
                  ),
                );
              },
            ),
            Expanded(
              child: TabBarView(
                children: [
                  _buildLiveTab(api),
                  _buildAdviceTab(api),
                  _buildCropsTab(api),
                  _buildSatelliteTab(api),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildLiveTab(AgriApiClient api) {
    return FutureBuilder<LiveSoilModel>(
      future: api.fetchLiveSoil(widget.plot.id),
      builder: (context, snap) {
        if (snap.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snap.hasError || !snap.hasData) {
          return Center(child: Text('Unable to load live data: ${snap.error}'));
        }
        final live = snap.data!;
        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            Wrap(
              spacing: 8,
              children: [
                if (live.isSimulated)
                  const Chip(label: Text('Simulated'), avatar: Icon(Icons.science, size: 18)),
                Chip(label: Text(live.isOnline ? 'Online' : 'Offline')),
                if (live.deviceStatus == 'check_sensor' || live.qualityFlag == 'invalid')
                  const Chip(
                    label: Text('Check sensor'),
                    backgroundColor: Colors.redAccent,
                  ),
              ],
            ),
            const SizedBox(height: 12),
            _metricTile('Soil Moisture', '${live.soilMoisture ?? "--"} %'),
            _metricTile('Soil Temperature', '${live.soilTemp ?? "--"} °C'),
            _metricTile('pH', '${live.ph ?? "--"}'),
            _metricTile('EC', '${live.ec ?? "--"} dS/m'),
            _metricTile('Air Temp / Humidity', '${live.airTemp ?? "--"} °C / ${live.humidity ?? "--"} %'),
            _metricTile('Battery', '${live.battery} %'),
          ],
        );
      },
    );
  }

  Widget _metricTile(String label, String value) {
    return AgriGlassCard(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        children: [
          Container(
            width: 8,
            height: 8,
            decoration: const BoxDecoration(
              shape: BoxShape.circle,
              color: AgriColors.lime,
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              label,
              style: const TextStyle(color: AgriColors.textSecondary, fontSize: 14),
            ),
          ),
          Text(
            value,
            style: const TextStyle(
              color: AgriColors.textPrimary,
              fontSize: 16,
              fontWeight: FontWeight.w800,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildAdviceTab(AgriApiClient api) {
    return FutureBuilder<IrrigationAdviceModel>(
      future: api.fetchIrrigationAdvice(widget.plot.id),
      builder: (context, snap) {
        if (snap.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snap.hasError || !snap.hasData) {
          return Center(child: Text('Unable to load advice: ${snap.error}'));
        }
        final advice = snap.data!;
        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            if (advice.staleWarning != null)
              AgriGlassCard(
                margin: const EdgeInsets.only(bottom: 10),
                borderColor: AgriColors.gold.withValues(alpha: 0.45),
                child: ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.warning_amber, color: AgriColors.gold),
                  title: Text(advice.staleWarning!, style: const TextStyle(color: AgriColors.gold)),
                ),
              ),
            Card(
              child: ListTile(
                leading: const Icon(Icons.water_drop, color: Colors.blue),
                title: Text(advice.action, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                subtitle: Text('${advice.amountMm} mm (${advice.amountLitres.toStringAsFixed(0)} L)'),
              ),
            ),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Why?', style: TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 6),
                    Text(advice.explanation),
                    const SizedBox(height: 8),
                    Text(
                      'Inputs: Moisture ${advice.why['soil_moisture_pct']}%, '
                      'ET0 ${advice.why['et0_mm_day']} mm/d, Kc ${advice.why['kc']}, '
                      '48h Rain ${advice.why['forecast_rain_48h_mm']} mm',
                    ),
                  ],
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(advice.disclaimer, style: const TextStyle(fontStyle: FontStyle.italic)),
            ),
          ],
        );
      },
    );
  }

  Widget _buildCropsTab(AgriApiClient api) {
    return FutureBuilder<PlotCropsModel>(
      future: api.fetchPlotCrops(widget.plot.id),
      builder: (context, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final crops = snap.data!;
        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            const Text('Recommended Next Crops', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16)),
            const SizedBox(height: 8),
            for (final rec in crops.recommendations)
              Card(
                child: ListTile(
                  title: Text('${rec.crop} (Score: ${rec.totalScore.toStringAsFixed(1)})'),
                  subtitle: Text(rec.reasons.join(' ')),
                ),
              ),
            Padding(
              padding: const EdgeInsets.all(8),
              child: Text(crops.disclaimer, style: const TextStyle(fontStyle: FontStyle.italic)),
            ),
          ],
        );
      },
    );
  }

  Color _ndviColor(String status) {
    switch (status) {
      case 'healthy':
        return const Color(0xFF15803D);
      case 'moderate':
        return const Color(0xFFD97706);
      default:
        return const Color(0xFFDC2626);
    }
  }

  Widget _buildSatelliteTab(AgriApiClient api) {
    return FutureBuilder<Map<String, dynamic>>(
      future: api.fetchSatelliteNdvi(widget.plot.id),
      builder: (context, snap) {
        if (snap.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator(color: AgriColors.lime));
        }
        if (snap.hasError || !snap.hasData) {
          return Center(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: AgriGlassCard(
                child: Text('Unable to load Sentinel-2 NDVI: ${snap.error}'),
              ),
            ),
          );
        }

        final data = snap.data!;
        final meanNdvi = (data['mean_ndvi'] as num).toDouble();
        final minNdvi = (data['min_ndvi'] as num).toDouble();
        final maxNdvi = (data['max_ndvi'] as num).toDouble();
        final healthLabel = (data['health_label'] ?? 'Healthy Canopy').toString();
        final source = (data['source'] ?? 'Copernicus Sentinel-2 L2A').toString();
        final cloudPct = (data['cloud_cover_pct'] as num?)?.toDouble() ?? 0.0;
        final advisory = (data['advisory'] ?? '').toString();
        final zones = (data['zones'] as List<dynamic>?) ?? [];
        final center = LatLng(widget.plot.centroidLat, widget.plot.centroidLon);

        return ListView(
          padding: const EdgeInsets.all(12),
          children: [
            AgriGlassCard(
              glow: true,
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      AgriPillBadge(label: source, icon: Icons.satellite_alt),
                      const Spacer(),
                      AgriPillBadge(
                        label: healthLabel,
                        color: meanNdvi >= 0.65 ? AgriColors.lime : AgriColors.warning,
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      _ndviStat('Mean NDVI', meanNdvi.toStringAsFixed(2), AgriColors.lime),
                      _ndviStat('Range', '${minNdvi.toStringAsFixed(2)}–${maxNdvi.toStringAsFixed(2)}', AgriColors.textPrimary),
                      _ndviStat('Cloud Cover', '${cloudPct.toStringAsFixed(1)}%', AgriColors.gold),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            ClipRRect(
              borderRadius: BorderRadius.circular(18),
              child: SizedBox(
                height: 270,
                child: FlutterMap(
                  options: MapOptions(
                    initialCenter: center,
                    initialZoom: 17.8,
                    maxZoom: 20.0,
                  ),
                  children: [
                    TileLayer(
                      urlTemplate: 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
                      maxNativeZoom: 20,
                      userAgentPackageName: 'com.agrisense.mobile',
                    ),
                    PolygonLayer(
                      polygons: zones.map((z) {
                        final zm = z as Map<String, dynamic>;
                        final poly = (zm['polygon'] as List<dynamic>)
                            .map((pt) => LatLng((pt[1] as num).toDouble(), (pt[0] as num).toDouble()))
                            .toList();
                        final c = _ndviColor((zm['status'] ?? 'moderate').toString());
                        return Polygon(
                          points: poly,
                          color: c.withValues(alpha: 0.45),
                          borderColor: c.withValues(alpha: 0.85),
                          borderStrokeWidth: 1.0,
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 10),
            const Row(
              mainAxisAlignment: MainAxisAlignment.spaceEvenly,
              children: [
                AgriPillBadge(label: 'Healthy >0.65', color: Color(0xFF15803D)),
                AgriPillBadge(label: 'Moderate 0.45–0.65', color: Color(0xFFD97706)),
                AgriPillBadge(label: 'Stressed <0.45', color: Color(0xFFDC2626)),
              ],
            ),
            const SizedBox(height: 12),
            AgriGlassCard(
              padding: const EdgeInsets.all(14),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(Icons.eco_outlined, color: AgriColors.lime, size: 20),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      advisory,
                      style: const TextStyle(color: AgriColors.textPrimary, fontSize: 13, height: 1.4),
                    ),
                  ),
                ],
              ),
            ),
          ],
        );
      },
    );
  }

  Widget _ndviStat(String label, String value, Color accent) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(color: AgriColors.textSecondary, fontSize: 11)),
        const SizedBox(height: 2),
        Text(value, style: TextStyle(color: accent, fontSize: 17, fontWeight: FontWeight.w800)),
      ],
    );
  }
}
