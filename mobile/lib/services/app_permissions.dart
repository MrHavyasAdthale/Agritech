import 'package:flutter/foundation.dart';
import 'package:permission_handler/permission_handler.dart';

/// Asks once for the phone permissions the app uses: precise location (live GPS),
/// camera (leaf scan), photos and videos (gallery), and files on older Android.
Future<void> requestAppPermissions() async {
  if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
  try {
    await [
      Permission.locationWhenInUse,
      Permission.camera,
      Permission.photos,
      Permission.videos,
      Permission.storage,
    ].request();
  } catch (_) {
    // Never block the app if a permission dialog fails.
  }
}
