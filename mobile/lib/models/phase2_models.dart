class IrrigationAdviceModel {
  IrrigationAdviceModel({
    required this.plotId,
    required this.crop,
    required this.growthStage,
    required this.action,
    required this.amountMm,
    required this.amountLitres,
    required this.why,
    required this.explanation,
    required this.disclaimer,
    this.staleWarning,
  });

  final String plotId;
  final String crop;
  final String growthStage;
  final String action;
  final double amountMm;
  final double amountLitres;
  final Map<String, dynamic> why;
  final String explanation;
  final String disclaimer;
  final String? staleWarning;

  factory IrrigationAdviceModel.fromJson(Map<String, dynamic> json) {
    return IrrigationAdviceModel(
      plotId: json['plot_id'] as String,
      crop: json['crop'] as String,
      growthStage: json['growth_stage'] as String,
      action: json['action'] as String,
      amountMm: (json['amount_mm'] as num).toDouble(),
      amountLitres: (json['amount_litres'] as num).toDouble(),
      why: (json['why'] as Map<String, dynamic>),
      explanation: json['explanation'] as String,
      disclaimer: json['disclaimer'] as String,
      staleWarning: json['stale_warning'] as String?,
    );
  }
}

class AlertModel {
  AlertModel({
    required this.id,
    required this.plotId,
    required this.alertType,
    required this.severity,
    required this.message,
    required this.reason,
    required this.acknowledged,
    required this.createdAt,
  });

  final int id;
  final String plotId;
  final String alertType;
  final String severity;
  final String message;
  final String reason;
  final bool acknowledged;
  final String createdAt;

  factory AlertModel.fromJson(Map<String, dynamic> json) {
    return AlertModel(
      id: json['id'] as int,
      plotId: json['plot_id'] as String,
      alertType: json['alert_type'] as String,
      severity: json['severity'] as String,
      message: json['message'] as String,
      reason: json['reason'] as String,
      acknowledged: json['acknowledged'] as bool,
      createdAt: json['created_at'] as String,
    );
  }
}

class HomeActionCardModel {
  HomeActionCardModel({
    required this.plotId,
    required this.plotName,
    required this.crop,
    required this.irrigationAction,
    required this.amountMm,
    required this.isSimulated,
    this.topAlert,
  });

  final String plotId;
  final String plotName;
  final String crop;
  final String irrigationAction;
  final double amountMm;
  final bool isSimulated;
  final AlertModel? topAlert;

  factory HomeActionCardModel.fromJson(Map<String, dynamic> json) {
    final alertJson = json['top_alert'] as Map<String, dynamic>?;
    return HomeActionCardModel(
      plotId: json['plot_id'] as String,
      plotName: json['plot_name'] as String,
      crop: json['crop'] as String,
      irrigationAction: json['irrigation_action'] as String,
      amountMm: (json['amount_mm'] as num).toDouble(),
      isSimulated: (json['is_simulated'] as bool?) ?? true,
      topAlert: alertJson != null ? AlertModel.fromJson(alertJson) : null,
    );
  }
}
