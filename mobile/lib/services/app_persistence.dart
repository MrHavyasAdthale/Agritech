import '../data/local_db.dart';
import 'api_client.dart';

/// Persists login session, farm setup, and rover patrol data across app restarts.
class AppPersistence {
  static const _kAuthSession = 'auth_session';
  static const _kSetupDone = 'farm_setup_done';
  static const _kRobotId = 'selected_robot_id';
  static const _kPlotId = 'configured_plot_id';
  static const _kRoverPatrol = 'rover_patrol_data';

  static Future<void> saveAuthSession(AuthSession session) async {
    final store = await OfflineCacheStore.instance();
    await store.putJson(_kAuthSession, session.toJson());
  }

  static Future<AuthSession?> loadAuthSession() async {
    final store = await OfflineCacheStore.instance();
    final raw = await store.getJson(_kAuthSession);
    if (raw is Map<String, dynamic>) {
      return AuthSession.fromJson(raw);
    }
    if (raw is Map) {
      return AuthSession.fromJson(Map<String, dynamic>.from(raw));
    }
    return null;
  }

  static Future<void> saveSetup({
    required bool setupDone,
    required String robotId,
    String? plotId,
  }) async {
    final store = await OfflineCacheStore.instance();
    await store.putJson(_kSetupDone, setupDone);
    await store.putJson(_kRobotId, robotId);
    if (plotId != null && plotId.isNotEmpty) {
      await store.putJson(_kPlotId, plotId);
    }
  }

  static Future<Map<String, dynamic>> loadSetup() async {
    final store = await OfflineCacheStore.instance();
    final setupDone = (await store.getJson(_kSetupDone)) == true;
    final robotId = await store.getJson(_kRobotId) as String?;
    final plotId = await store.getJson(_kPlotId) as String?;
    return {
      'setup_done': setupDone,
      'robot_id': robotId,
      'plot_id': plotId,
    };
  }

  static Future<void> saveRoverPatrol(Map<String, dynamic> data) async {
    final store = await OfflineCacheStore.instance();
    await store.putJson(_kRoverPatrol, data);
  }

  static Future<Map<String, dynamic>?> loadRoverPatrol() async {
    final store = await OfflineCacheStore.instance();
    final raw = await store.getJson(_kRoverPatrol);
    if (raw is Map<String, dynamic>) return raw;
    if (raw is Map) return Map<String, dynamic>.from(raw);
    return null;
  }

  static Future<void> clearSession() async {
    final store = await OfflineCacheStore.instance();
    await store.removeKey(_kAuthSession);
    await store.removeKey(_kSetupDone);
    await store.removeKey(_kPlotId);
  }
}
