class PlotModel {
  PlotModel({
    required this.id,
    required this.name,
    required this.coordinates,
    required this.centroidLat,
    required this.centroidLon,
    required this.areaHectares,
    required this.areaAcres,
    required this.currentCrop,
    required this.colorHex,
    required this.healthStatus,
  });

  final String id;
  final String name;
  final List<List<double>> coordinates;
  final double centroidLat;
  final double centroidLon;
  final double areaHectares;
  final double areaAcres;
  final String currentCrop;
  final String colorHex;
  final String healthStatus;

  factory PlotModel.fromJson(Map<String, dynamic> json) {
    final rawCoords = (json['coordinates'] as List<dynamic>)
        .map((pt) => (pt as List<dynamic>).map((v) => (v as num).toDouble()).toList())
        .toList();
    return PlotModel(
      id: json['id'] as String,
      name: json['name'] as String,
      coordinates: rawCoords,
      centroidLat: (json['centroid_lat'] as num).toDouble(),
      centroidLon: (json['centroid_lon'] as num).toDouble(),
      areaHectares: (json['area_hectares'] as num).toDouble(),
      areaAcres: (json['area_acres'] as num).toDouble(),
      currentCrop: json['current_crop'] as String,
      colorHex: json['color_hex'] as String,
      healthStatus: (json['health_status'] as String?) ?? 'unknown',
    );
  }
}

class LiveSoilModel {
  LiveSoilModel({
    required this.plotId,
    required this.isSimulated,
    required this.deviceStatus,
    required this.isOnline,
    required this.battery,
    this.soilMoisture,
    this.soilTemp,
    this.ph,
    this.ec,
    this.airTemp,
    this.humidity,
    this.qualityFlag = 'valid',
  });

  final String plotId;
  final bool isSimulated;
  final String deviceStatus;
  final bool isOnline;
  final int battery;
  final double? soilMoisture;
  final double? soilTemp;
  final double? ph;
  final double? ec;
  final double? airTemp;
  final double? humidity;
  final String qualityFlag;

  factory LiveSoilModel.fromJson(Map<String, dynamic> json) {
    final devices = (json['devices'] as List<dynamic>);
    final firstDev = devices.isNotEmpty ? devices.first as Map<String, dynamic> : null;
    final reading = json['latest_reading'] as Map<String, dynamic>?;
    return LiveSoilModel(
      plotId: json['plot_id'] as String,
      isSimulated: (json['is_simulated'] as bool?) ?? true,
      deviceStatus: (firstDev?['status'] as String?) ?? 'offline',
      isOnline: (firstDev?['is_online'] as bool?) ?? false,
      battery: (firstDev?['battery'] as int?) ?? 0,
      soilMoisture: (reading?['soil_moisture'] as num?)?.toDouble(),
      soilTemp: (reading?['soil_temp'] as num?)?.toDouble(),
      ph: (reading?['ph'] as num?)?.toDouble(),
      ec: (reading?['ec'] as num?)?.toDouble(),
      airTemp: (reading?['air_temp'] as num?)?.toDouble(),
      humidity: (reading?['humidity'] as num?)?.toDouble(),
      qualityFlag: (reading?['quality_flag'] as String?) ?? 'valid',
    );
  }
}

class HistoryPointModel {
  HistoryPointModel({required this.bucket, this.soilMoisture, this.soilTemp, this.ph});

  final String bucket;
  final double? soilMoisture;
  final double? soilTemp;
  final double? ph;

  factory HistoryPointModel.fromJson(Map<String, dynamic> json) {
    return HistoryPointModel(
      bucket: json['bucket'] as String,
      soilMoisture: (json['soil_moisture'] as num?)?.toDouble(),
      soilTemp: (json['soil_temp'] as num?)?.toDouble(),
      ph: (json['ph'] as num?)?.toDouble(),
    );
  }
}

class WeatherModel {
  WeatherModel({
    required this.lastUpdated,
    required this.isCachedFallback,
    this.temperatureC,
    this.humidityPct,
    this.precipitationMm,
    this.windSpeedKmh,
  });

  final String lastUpdated;
  final bool isCachedFallback;
  final double? temperatureC;
  final double? humidityPct;
  final double? precipitationMm;
  final double? windSpeedKmh;

  factory WeatherModel.fromJson(Map<String, dynamic> json) {
    return WeatherModel(
      lastUpdated: json['last_updated'] as String,
      isCachedFallback: (json['is_cached_fallback'] as bool?) ?? false,
      temperatureC: (json['temperature_c'] as num?)?.toDouble(),
      humidityPct: (json['humidity_pct'] as num?)?.toDouble(),
      precipitationMm: (json['precipitation_mm'] as num?)?.toDouble(),
      windSpeedKmh: (json['wind_speed_kmh'] as num?)?.toDouble(),
    );
  }
}
