import 'dart:async';
import 'dart:convert';

import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';

/// Last GPS accuracy in metres (null when the position came from the IP fallback).
double? lastAccuracyMeters;

Future<bool> _ensurePermission() async {
  if (!await Geolocator.isLocationServiceEnabled()) {
    await Geolocator.openLocationSettings();
    if (!await Geolocator.isLocationServiceEnabled()) return false;
  }
  var perm = await Geolocator.checkPermission();
  if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
  return perm == LocationPermission.always || perm == LocationPermission.whileInUse;
}

final _precise = AndroidSettings(
  accuracy: LocationAccuracy.bestForNavigation,
  distanceFilter: 1,
  intervalDuration: Duration(seconds: 2),
);

/// Phone GPS first (high accuracy, a few metres outdoors). Falls back to IP location only if GPS fails.
Future<LatLng?> getBrowserOrIpLocation() async {
  try {
    if (await _ensurePermission()) {
      final pos = await Geolocator.getCurrentPosition(locationSettings: _precise)
          .timeout(const Duration(seconds: 20));
      lastAccuracyMeters = pos.accuracy;
      return LatLng(pos.latitude, pos.longitude);
    }
  } catch (_) {
    try {
      final last = await Geolocator.getLastKnownPosition();
      if (last != null) {
        lastAccuracyMeters = last.accuracy;
        return LatLng(last.latitude, last.longitude);
      }
    } catch (_) {}
  }
  lastAccuracyMeters = null;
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

/// Live position updates (every ~2 s or 1 m of movement) with accuracy in metres.
Stream<(LatLng, double)> watchLocation() async* {
  if (!await _ensurePermission()) return;
  yield* Geolocator.getPositionStream(locationSettings: _precise)
      .map((p) => (LatLng(p.latitude, p.longitude), p.accuracy));
}
