// ignore_for_file: avoid_web_libraries_in_flutter, deprecated_member_use
import 'dart:async';
import 'dart:convert';
import 'dart:html' as html;

import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

Future<LatLng?> getBrowserOrIpLocation() async {
  try {
    final pos = await html.window.navigator.geolocation.getCurrentPosition(
      enableHighAccuracy: true,
      timeout: const Duration(seconds: 8),
      maximumAge: Duration.zero,
    );
    final lat = pos.coords?.latitude?.toDouble();
    final lon = pos.coords?.longitude?.toDouble();
    if (lat != null && lon != null) {
      return LatLng(lat, lon);
    }
  } catch (_) {
    // Fall back to IP-based approximate location if browser GPS is blocked
  }

  try {
    final resp = await http.get(Uri.parse('https://ipapi.co/json/')).timeout(const Duration(seconds: 5));
    if (resp.statusCode == 200) {
      final data = jsonDecode(resp.body) as Map<String, dynamic>;
      final lat = (data['latitude'] as num?)?.toDouble();
      final lon = (data['longitude'] as num?)?.toDouble();
      if (lat != null && lon != null) return LatLng(lat, lon);
    }
  } catch (_) {}
  return null;
}

double? lastAccuracyMeters;

Stream<(LatLng, double)> watchLocation() async* {
  final p = await getBrowserOrIpLocation();
  if (p != null) yield (p, 50.0);
}
