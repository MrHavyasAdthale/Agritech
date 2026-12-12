import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:path/path.dart' as p;
import 'package:path_provider/path_provider.dart';

/// Lightweight Drift-backed key-value & sync-queue SQLite store for offline mode (M9, F17).
class OfflineCacheStore {
  OfflineCacheStore._(this._executor);

  final QueryExecutor _executor;
  static OfflineCacheStore? _instance;

  static Future<OfflineCacheStore> instance() async {
    if (_instance != null) return _instance!;
    final dir = await getApplicationDocumentsDirectory();
    final file = File(p.join(dir.path, 'agrisense_offline.sqlite'));
    final db = NativeDatabase.createInBackground(file);
    final store = OfflineCacheStore._(db);
    await store._ensureTables();
    _instance = store;
    return store;
  }

  Future<void> _ensureTables() async {
    await _executor.runCustom(
      'CREATE TABLE IF NOT EXISTS cached_kv ('
      'cache_key TEXT PRIMARY KEY, '
      'payload_json TEXT NOT NULL, '
      'updated_at TEXT NOT NULL'
      ')',
    );
    await _executor.runCustom(
      'CREATE TABLE IF NOT EXISTS sync_queue ('
      'id INTEGER PRIMARY KEY AUTOINCREMENT, '
      'entity_type TEXT NOT NULL, '
      'payload_json TEXT NOT NULL, '
      'created_at TEXT NOT NULL'
      ')',
    );
  }

  Future<void> putJson(String key, Object value) async {
    await _executor.runCustom(
      'INSERT OR REPLACE INTO cached_kv (cache_key, payload_json, updated_at) VALUES (?, ?, ?)',
      [key, jsonEncode(value), DateTime.now().toUtc().toIso8601String()],
    );
  }

  Future<dynamic> getJson(String key) async {
    final rows = await _executor.runSelect(
      'SELECT payload_json FROM cached_kv WHERE cache_key = ?',
      [key],
    );
    if (rows.isEmpty) return null;
    return jsonDecode(rows.first['payload_json'] as String);
  }

  Future<void> removeKey(String key) async {
    await _executor.runCustom(
      'DELETE FROM cached_kv WHERE cache_key = ?',
      [key],
    );
  }

  Future<void> enqueueSync(String entityType, Map<String, dynamic> payload) async {
    await _executor.runCustom(
      'INSERT INTO sync_queue (entity_type, payload_json, created_at) VALUES (?, ?, ?)',
      [entityType, jsonEncode(payload), DateTime.now().toUtc().toIso8601String()],
    );
  }
}
