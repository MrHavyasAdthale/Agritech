import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

import 'live_location_io.dart' if (dart.library.html) 'live_location_web.dart' as impl;

class NearbyFieldResult {
  const NearbyFieldResult({
    required this.name,
    required this.center,
    required this.polygon,
    required this.kind,
  });

  final String name;
  final LatLng center;
  final List<LatLng> polygon;
  final String kind;
}

Future<LatLng?> fetchLiveUserLocation() => impl.getBrowserOrIpLocation();

/// Accuracy of the last fix in metres (null = approximate IP location).
double? get lastLocationAccuracy => impl.lastAccuracyMeters;

/// Live GPS updates: (position, accuracy in metres).
Stream<(LatLng, double)> watchLiveUserLocation() => impl.watchLocation();

Future<String?> reverseGeocodeLabel(LatLng pos) async {
  try {
    final uri = Uri.parse(
      'https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&addressdetails=1&lat=${pos.latitude}&lon=${pos.longitude}',
    );
    final resp = await http.get(uri, headers: {'User-Agent': 'AgriSense/1.0'}).timeout(const Duration(seconds: 5));
    if (resp.statusCode != 200) return null;
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final addr = (data['address'] as Map<String, dynamic>?) ?? {};
    final building = [data['name'], addr['building'], addr['amenity'], addr['shop'], addr['office']]
        .whereType<String>()
        .firstWhere((s) => s.trim().isNotEmpty, orElse: () => '');
    final street = [addr['house_number'], addr['road']].whereType<String>().join(' ').trim();
    final parts = [
      if (building.isNotEmpty) building,
      if (street.isNotEmpty) street,
      addr['suburb'] ?? addr['neighbourhood'] ?? addr['village'] ?? addr['town'],
      addr['city'] ?? addr['county'] ?? addr['state_district'],
    ].whereType<String>().where((s) => s.trim().isNotEmpty).toList();
    if (parts.isNotEmpty) return parts.join(', ');
    return data['display_name']?.toString().split(',').take(2).join(', ');
  } catch (_) {
    return null;
  }
}

/// Queries OpenStreetMap Overpass API for agricultural fields, meadows, gardens,
/// or green spaces near the user's live location.
Future<NearbyFieldResult?> findNearestField(LatLng userPos) async {
  const distance = Distance();
  final query = '''
[out:json][timeout:6];
(
  way["landuse"~"farmland|farm|meadow|orchard|grass|greenfield|village_green"](around:700,${userPos.latitude},${userPos.longitude});
  way["leisure"~"park|garden"](around:700,${userPos.latitude},${userPos.longitude});
);
out geom 10;
''';

  try {
    final resp = await http
        .post(
          Uri.parse('https://overpass-api.de/api/interpreter'),
          body: {'data': query},
        )
        .timeout(const Duration(seconds: 7));
    if (resp.statusCode != 200) return null;

    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final elements = (data['elements'] as List<dynamic>?) ?? [];
    NearbyFieldResult? best;
    double bestDistM = double.infinity;

    for (final el in elements) {
      final geom = (el['geometry'] as List<dynamic>?) ?? [];
      if (geom.length < 3) continue;

      final pts = geom
          .map((g) => LatLng((g['lat'] as num).toDouble(), (g['lon'] as num).toDouble()))
          .toList();
      final avgLat = pts.map((p) => p.latitude).reduce((a, b) => a + b) / pts.length;
      final avgLon = pts.map((p) => p.longitude).reduce((a, b) => a + b) / pts.length;
      final center = LatLng(avgLat, avgLon);
      final d = distance.as(LengthUnit.Meter, userPos, center);
      if (d < bestDistM) {
        bestDistM = d;
        final tags = (el['tags'] as Map<String, dynamic>?) ?? {};
        final kind = (tags['landuse'] ?? tags['leisure'] ?? 'field').toString();
        final rawName = (tags['name'] ?? '').toString().trim();
        final name = rawName.isNotEmpty
            ? rawName
            : 'Nearby ${kind[0].toUpperCase()}${kind.substring(1)} (${d.round()}m)';
        best = NearbyFieldResult(name: name, center: center, polygon: pts, kind: kind);
      }
    }
    return best;
  } catch (_) {
    return null;
  }
}
