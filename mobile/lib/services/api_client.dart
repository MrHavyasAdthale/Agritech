import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:http/http.dart' as http;

import '../models/phase1_models.dart';
import '../models/phase2_models.dart';
import '../models/phase3_models.dart';
import '../models/phase4_models.dart';

class AgriApiClient {
  AgriApiClient({String? baseUrl})
      : baseUrl = baseUrl ??
            (kIsWeb
                ? ((Uri.base.host == 'localhost' || Uri.base.host == '127.0.0.1' || Uri.base.host.isEmpty)
                    ? 'http://127.0.0.1:8000'
                    : Uri.base.origin)
                : (defaultTargetPlatform == TargetPlatform.windows
                    ? 'http://127.0.0.1:8000'
                    : 'https://agrisense-pz3c.onrender.com'));

  final String baseUrl;

  Future<List<PlotModel>> fetchPlots() async {
    final resp = await http.get(Uri.parse('$baseUrl/api/plots')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load plots');
    final list = jsonDecode(resp.body) as List<dynamic>;
    return list.map((item) => PlotModel.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<LiveSoilModel> fetchLiveSoil(String plotId) async {
    final resp = await http.get(Uri.parse('$baseUrl/api/plots/$plotId/live')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load live soil');
    return LiveSoilModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<List<HistoryPointModel>> fetchHistory(String plotId, {String range = 'week'}) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/history?range=$range'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load history');
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final series = data['series'] as List<dynamic>;
    return series.map((item) => HistoryPointModel.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<WeatherModel> fetchWeather(String plotId) async {
    final resp = await http.get(Uri.parse('$baseUrl/api/plots/$plotId/weather')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load weather');
    return WeatherModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<IrrigationAdviceModel> fetchIrrigationAdvice(String plotId) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/advice/irrigation'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load irrigation advice');
    return IrrigationAdviceModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<List<AlertModel>> fetchAlerts() async {
    final resp = await http.get(Uri.parse('$baseUrl/api/alerts')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load alerts');
    final list = jsonDecode(resp.body) as List<dynamic>;
    return list.map((item) => AlertModel.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<void> acknowledgeAlert(int alertId) async {
    final resp = await http
        .post(Uri.parse('$baseUrl/api/alerts/$alertId/acknowledge'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to acknowledge alert');
  }

  Future<List<HomeActionCardModel>> fetchHomeActions() async {
    final resp = await http.get(Uri.parse('$baseUrl/api/home/actions')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load home actions');
    final list = jsonDecode(resp.body) as List<dynamic>;
    return list.map((item) => HomeActionCardModel.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<String> triggerDemoScenario(String scenario, {String plotId = 'PLOT-001'}) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/demo/scenario'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'scenario': scenario, 'plot_id': plotId}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Scenario failed');
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    return data['detail'] as String;
  }

  Future<ScanResultModel> syncObservation({
    required String plotId,
    required String label,
    required double confidence,
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/observations'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'plot_id': plotId,
            'predicted_label': label,
            'confidence': confidence,
            'source': 'mobile_camera',
            'mode': 'real',
          }),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 201) throw Exception('Sync failed');
    final data = jsonDecode(resp.body) as Map<String, dynamic>;
    final details = data['more_details'] as Map<String, dynamic>?;
    return ScanResultModel(
      label: data['predicted_label'] as String,
      confidence: (data['confidence'] as num).toDouble(),
      isUncertain: data['is_uncertain'] as bool,
      uncertaintyMessage: data['uncertainty_message'] as String?,
      moreDetailsSource: details?['source_name'] as String?,
      moreDetailsChunks: details != null ? List<String>.from(details['retrieved_chunks'] as List<dynamic>) : const [],
      syncedOnline: true,
    );
  }

  Future<MarketOverviewModel> fetchMarketPrices(String commodity) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/market/prices?commodity=$commodity'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load market prices');
    return MarketOverviewModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<PlotCropsModel> fetchPlotCrops(String plotId) async {
    final resp = await http.get(Uri.parse('$baseUrl/api/plots/$plotId/crops')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load crops');
    return PlotCropsModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<SoilMapModel> fetchSoilMap(String plotId, {String parameter = 'soil_moisture'}) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/soil-map?parameter=$parameter'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load soil map');
    return SoilMapModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<Map<String, dynamic>> planRoverMission(String plotId) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/plots/$plotId/missions'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'sampling_pattern': 'zigzag', 'point_spacing_m': 25.0}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 201) throw Exception('Failed to plan mission');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> sendMissionCommand(String missionId, String command) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/missions/$missionId/command'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'command': command}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Mission command failed');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchLatestWokwi() async {
    final resp = await http.get(Uri.parse('$baseUrl/api/wokwi/latest')).timeout(const Duration(seconds: 5));
    if (resp.statusCode != 200) return {'connected': false};
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> runSimulatedRobotAcrossField({
    required String plotId,
    required String robotId,
    String pattern = 'free',
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/plots/$plotId/missions/run-simulated'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'robot_id': robotId,
            'sampling_pattern': pattern,
            'point_spacing_m': 40.0,
          }),
        )
        .timeout(const Duration(seconds: 15));
    if (resp.statusCode != 200) throw Exception('Failed to run simulated robot');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<PlotModel> updatePlotLandmark({
    required String plotId,
    required double lat,
    required double lon,
    double halfSpanDeg = 0.0006,
    String? name,
  }) async {
    final coords = [
      [lon - halfSpanDeg, lat - halfSpanDeg],
      [lon + halfSpanDeg, lat - halfSpanDeg],
      [lon + halfSpanDeg, lat + halfSpanDeg],
      [lon - halfSpanDeg, lat + halfSpanDeg],
    ];
    final body = <String, dynamic>{'coordinates': coords};
    if (name != null && name.isNotEmpty) body['name'] = name;
    final resp = await http
        .patch(
          Uri.parse('$baseUrl/api/plots/$plotId'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(body),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to update plot landmark');
    return PlotModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<PlotModel> updatePlotPolygon({
    required String plotId,
    required List<List<double>> coordinates,
  }) async {
    final resp = await http
        .patch(
          Uri.parse('$baseUrl/api/plots/$plotId'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'coordinates': coordinates}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to update plot boundary');
    return PlotModel.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<List<Map<String, dynamic>>> fetchOutbreaks() async {
    final resp = await http.get(Uri.parse('$baseUrl/api/outbreaks')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load outbreaks');
    return List<Map<String, dynamic>>.from(jsonDecode(resp.body) as List<dynamic>);
  }

  Future<Map<String, dynamic>> fetchDiary(String plotId) async {
    final resp = await http.get(Uri.parse('$baseUrl/api/plots/$plotId/expenses')).timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load diary');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchFertilizerPlan(String plotId) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/advice/fertilizer'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load fertilizer plan');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchSatelliteNdvi(String plotId) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/satellite-ndvi'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load Sentinel-2 NDVI');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchRoverSummary(String plotId) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/rover-summary'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load rover summary');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchAgentBrief(String plotId) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/plots/$plotId/agent/brief'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load AgriSense Agent brief');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> captureRoverLeafScan(String plotId, {required String robotId}) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/plots/$plotId/agent/rover-leaf-scan'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'robot_id': robotId}),
        )
        .timeout(const Duration(seconds: 10));
    if (resp.statusCode != 200) throw Exception('Failed to capture rover leaf photo');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> askAgent(String plotId, String question) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/plots/$plotId/agent/ask'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'question': question}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Agent question failed');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> fetchDatabaseOverview() async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/database/overview'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) throw Exception('Failed to load database overview');
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> lookupUserByPhone(String phone) async {
    final resp = await http
        .get(Uri.parse('$baseUrl/api/auth/user/lookup?phone=${Uri.encodeQueryComponent(phone)}'))
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) return {'found': false, 'setup_done': false};
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> requestUserOtp({required String phone}) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/auth/user/request-otp'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'phone': phone}),
        )
        .timeout(const Duration(seconds: 10));
    if (resp.statusCode != 200) {
      throw Exception(jsonDecode(resp.body)['detail'] ?? 'Failed to request OTP');
    }
    return jsonDecode(resp.body) as Map<String, dynamic>;
  }

  Future<AuthSession> loginUser({
    required String name,
    required String phone,
    required String otp,
    String language = 'en',
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/auth/user/login'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({'name': name, 'phone': phone, 'otp': otp, 'language': language}),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw Exception(jsonDecode(resp.body)['detail'] ?? 'User login failed');
    }
    return AuthSession.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<AuthSession> loginAdmin({
    required String adminId,
    required String passcode,
    required String robotId,
    required String appId,
  }) async {
    final resp = await http
        .post(
          Uri.parse('$baseUrl/api/auth/admin/login'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode({
            'admin_id': adminId,
            'passcode': passcode,
            'robot_id': robotId,
            'app_id': appId,
          }),
        )
        .timeout(const Duration(seconds: 8));
    if (resp.statusCode != 200) {
      throw Exception(jsonDecode(resp.body)['detail'] ?? 'Admin login failed');
    }
    return AuthSession.fromJson(jsonDecode(resp.body) as Map<String, dynamic>);
  }

  Future<void> saveUserSetup({
    required String accessToken,
    required String plotId,
    required String robotId,
  }) async {
    await http
        .post(
          Uri.parse('$baseUrl/api/auth/user/setup'),
          headers: {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer $accessToken',
          },
          body: jsonEncode({'plot_id': plotId, 'robot_id': robotId}),
        )
        .timeout(const Duration(seconds: 8));
  }
}

class AuthSession {
  AuthSession({
    required this.accessToken,
    required this.role,
    required this.displayName,
    this.robotId,
    this.appId,
    this.robotConnected = false,
    this.setupDone = false,
    this.configuredPlotId,
  });

  final String accessToken;
  final String role; // 'user' | 'admin'
  final String displayName;
  final String? robotId;
  final String? appId;
  final bool robotConnected;
  final bool setupDone;
  final String? configuredPlotId;

  bool get isAdmin => role == 'admin';

  Map<String, dynamic> toJson() => {
        'access_token': accessToken,
        'role': role,
        'display_name': displayName,
        'robot_id': robotId,
        'app_id': appId,
        'robot_connected': robotConnected,
        'setup_done': setupDone,
        'configured_plot_id': configuredPlotId,
      };

  factory AuthSession.fromJson(Map<String, dynamic> json) {
    return AuthSession(
      accessToken: json['access_token'] as String,
      role: json['role'] as String,
      displayName: json['display_name'] as String,
      robotId: json['robot_id'] as String?,
      appId: json['app_id'] as String?,
      robotConnected: (json['robot_connected'] as bool?) ?? false,
      setupDone: (json['setup_done'] as bool?) ?? false,
      configuredPlotId: json['configured_plot_id'] as String?,
    );
  }
}

final authSessionProvider = StateProvider<AuthSession?>((ref) => null);
final farmSetupDoneProvider = StateProvider<bool>((ref) => false);
final selectedRobotIdProvider = StateProvider<String>((ref) => 'ROV-AGRI-001');
final configuredPlotIdProvider = StateProvider<String?>((ref) => null);

final apiClientProvider = Provider<AgriApiClient>((ref) => AgriApiClient());
final plotsProvider = FutureProvider<List<PlotModel>>((ref) => ref.read(apiClientProvider).fetchPlots());
