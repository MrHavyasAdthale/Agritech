// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'AgriSense';

  @override
  String get navHome => 'Home';

  @override
  String get navPlots => 'Plots';

  @override
  String get navScan => 'Scan';

  @override
  String get navMarket => 'Market';

  @override
  String get navAlerts => 'Alerts';

  @override
  String get simulatedBadge => 'Simulated';

  @override
  String get checkSensor => 'Check sensor';

  @override
  String get uncertainResult =>
      'Uncertain result. Please consult an agriculture expert.';

  @override
  String get advisoryDisclaimer =>
      'Advisory. Confirm with your local agriculture officer.';
}
