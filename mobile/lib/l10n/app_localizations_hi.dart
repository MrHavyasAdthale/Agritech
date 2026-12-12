// ignore: unused_import
import 'package:intl/intl.dart' as intl;
import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appTitle => 'एग्रीसेंस';

  @override
  String get navHome => 'होम';

  @override
  String get navPlots => 'खेत';

  @override
  String get navScan => 'स्कैन';

  @override
  String get navMarket => 'बाज़ार';

  @override
  String get navAlerts => 'अलर्ट';

  @override
  String get simulatedBadge => 'सिमुलेटेड';

  @override
  String get checkSensor => 'सेंसर जांचें';

  @override
  String get uncertainResult =>
      'अनिश्चित परिणाम। कृपया कृषि विशेषज्ञ से सलाह लें।';

  @override
  String get advisoryDisclaimer =>
      'सलाह मात्र। अपने स्थानीय कृषि अधिकारी से पुष्टि करें।';
}
