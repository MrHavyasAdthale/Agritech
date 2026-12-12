class MarketOverviewModel {
  MarketOverviewModel({
    required this.commodity,
    required this.estimateLow,
    required this.estimateLikely,
    required this.estimateHigh,
    required this.estimateLabel,
    required this.trend,
    required this.modalHistory,
  });

  final String commodity;
  final double estimateLow;
  final double estimateLikely;
  final double estimateHigh;
  final String estimateLabel;
  final String trend;
  final List<double> modalHistory;

  factory MarketOverviewModel.fromJson(Map<String, dynamic> json) {
    final prices = json['prices'] as List<dynamic>;
    return MarketOverviewModel(
      commodity: json['commodity'] as String,
      estimateLow: (json['estimate_low'] as num).toDouble(),
      estimateLikely: (json['estimate_likely'] as num).toDouble(),
      estimateHigh: (json['estimate_high'] as num).toDouble(),
      estimateLabel: json['estimate_label'] as String,
      trend: json['trend'] as String,
      modalHistory: prices.map((e) => ((e as Map<String, dynamic>)['modal_price'] as num).toDouble()).toList(),
    );
  }
}

class CropScoreModel {
  CropScoreModel({required this.crop, required this.totalScore, required this.reasons});

  final String crop;
  final double totalScore;
  final List<String> reasons;

  factory CropScoreModel.fromJson(Map<String, dynamic> json) {
    return CropScoreModel(
      crop: json['crop'] as String,
      totalScore: (json['total_score'] as num).toDouble(),
      reasons: List<String>.from(json['reasons'] as List<dynamic>),
    );
  }
}

class PlotCropsModel {
  PlotCropsModel({required this.recommendations, required this.disclaimer});

  final List<CropScoreModel> recommendations;
  final String disclaimer;

  factory PlotCropsModel.fromJson(Map<String, dynamic> json) {
    final recs = json['recommendations'] as List<dynamic>;
    return PlotCropsModel(
      recommendations: recs.map((r) => CropScoreModel.fromJson(r as Map<String, dynamic>)).toList(),
      disclaimer: json['disclaimer'] as String,
    );
  }
}

class SoilMapCellModel {
  SoilMapCellModel({required this.latitude, required this.longitude, required this.value, required this.zone});

  final double latitude;
  final double longitude;
  final double value;
  final String zone;

  factory SoilMapCellModel.fromJson(Map<String, dynamic> json) {
    return SoilMapCellModel(
      latitude: (json['latitude'] as num).toDouble(),
      longitude: (json['longitude'] as num).toDouble(),
      value: (json['value'] as num).toDouble(),
      zone: json['zone'] as String,
    );
  }
}

class SoilMapModel {
  SoilMapModel({
    required this.parameter,
    required this.sampleCount,
    required this.cells,
    required this.label,
  });

  final String parameter;
  final int sampleCount;
  final List<SoilMapCellModel> cells;
  final String label;

  factory SoilMapModel.fromJson(Map<String, dynamic> json) {
    final raw = json['cells'] as List<dynamic>;
    return SoilMapModel(
      parameter: json['parameter'] as String,
      sampleCount: json['sample_count'] as int,
      cells: raw.map((c) => SoilMapCellModel.fromJson(c as Map<String, dynamic>)).toList(),
      label: json['label'] as String,
    );
  }
}
