class OfflineDiseaseEntry {
  OfflineDiseaseEntry({
    required this.crop,
    required this.diseaseName,
    required this.symptoms,
    required this.organicManagement,
    required this.chemicalManagement,
    required this.safetyNotes,
    required this.sourceName,
    required this.sourceUrl,
  });

  final String crop;
  final String diseaseName;
  final String symptoms;
  final List<String> organicManagement;
  final List<String> chemicalManagement;
  final String safetyNotes;
  final String sourceName;
  final String sourceUrl;

  factory OfflineDiseaseEntry.fromJson(Map<String, dynamic> json) {
    final names = json['disease_name'] as Map<String, dynamic>;
    return OfflineDiseaseEntry(
      crop: json['crop'] as String,
      diseaseName: (names['en'] as String?) ?? '',
      symptoms: json['symptoms'] as String,
      organicManagement: List<String>.from(json['organic_management'] as List<dynamic>),
      chemicalManagement: List<String>.from(json['chemical_management'] as List<dynamic>),
      safetyNotes: json['safety_notes'] as String,
      sourceName: json['source_name'] as String,
      sourceUrl: json['source_url'] as String,
    );
  }
}

class ScanResultModel {
  ScanResultModel({
    required this.label,
    required this.confidence,
    required this.isUncertain,
    this.uncertaintyMessage,
    this.moreDetailsSource,
    this.moreDetailsChunks = const [],
    this.syncedOnline = false,
  });

  final String label;
  final double confidence;
  final bool isUncertain;
  final String? uncertaintyMessage;
  final String? moreDetailsSource;
  final List<String> moreDetailsChunks;
  final bool syncedOnline;
}
