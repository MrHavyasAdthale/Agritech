import 'package:agrisense_mobile/main.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('AgriSense renders User/Admin LoginScreen by default', (WidgetTester tester) async {
    await tester.pumpWidget(const ProviderScope(child: AgriSenseApp()));
    expect(find.text('AgriSense Login'), findsOneWidget);
    expect(find.text('Farmer / User'), findsOneWidget);
    expect(find.text('Admin Site'), findsOneWidget);
  });
}
