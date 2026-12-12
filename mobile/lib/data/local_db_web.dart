import 'dart:convert';
import 'dart:js_interop';

@JS('window.localStorage')
external _WebStorage? get _localStorage;

extension type _WebStorage(JSObject _) implements JSObject {
  external String? getItem(String key);
  external void setItem(String key, String value);
  external void removeItem(String key);
}

/// Web persistent store backed by browser localStorage (with in-memory fallback).
class OfflineCacheStore {
  OfflineCacheStore._();

  static final OfflineCacheStore _instance = OfflineCacheStore._();
  final Map<String, String> _kv = {};
  final List<Map<String, dynamic>> _queue = [];

  static Future<OfflineCacheStore> instance() async => _instance;

  Future<void> putJson(String key, Object value) async {
    final encoded = jsonEncode(value);
    _kv[key] = encoded;
    try {
      _localStorage?.setItem('agrisense_$key', encoded);
    } catch (_) {}
  }

  Future<dynamic> getJson(String key) async {
    String? raw;
    try {
      raw = _localStorage?.getItem('agrisense_$key');
    } catch (_) {}
    raw ??= _kv[key];
    return raw == null ? null : jsonDecode(raw);
  }

  Future<void> removeKey(String key) async {
    _kv.remove(key);
    try {
      _localStorage?.removeItem('agrisense_$key');
    } catch (_) {}
  }

  Future<void> enqueueSync(String entityType, Map<String, dynamic> payload) async {
    _queue.add({'entity_type': entityType, 'payload': payload, 'created_at': DateTime.now().toUtc().toIso8601String()});
    try {
      _localStorage?.setItem('agrisense_sync_queue', jsonEncode(_queue));
    } catch (_) {}
  }
}
