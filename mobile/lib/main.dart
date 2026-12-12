import 'dart:ui';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'features/agent/agri_agent_screen.dart';
import 'features/alerts/alerts_screen.dart';
import 'features/auth/login_screen.dart';
import 'features/diary/farm_diary_screen.dart';
import 'features/home/home_screen.dart';
import 'features/outbreak/outbreak_screen.dart';
import 'features/plots/plots_screen.dart';
import 'features/setup/farm_setup_screen.dart';
import 'services/api_client.dart';
import 'services/app_permissions.dart';
import 'services/app_persistence.dart';
import 'services/rover_scheduler.dart';
import 'theme/agri_theme.dart';
import 'widgets/rover_status_bar.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Never let local storage block the first screen (the app stayed on the splash logo).
  AuthSession? savedSession;
  Map<String, dynamic> setup = const {};
  try {
    savedSession = await AppPersistence.loadAuthSession().timeout(const Duration(seconds: 6));
    setup = await AppPersistence.loadSetup().timeout(const Duration(seconds: 6));
  } catch (_) {}
  final savedSetupDone = setup['setup_done'] == true;
  final savedRobotId = setup['robot_id'] as String?;
  final savedPlotId = setup['plot_id'] as String?;

  runApp(
    ProviderScope(
      overrides: [
        if (savedSession != null) authSessionProvider.overrideWith((ref) => savedSession),
        if (savedSetupDone) farmSetupDoneProvider.overrideWith((ref) => true),
        if (savedRobotId != null && savedRobotId.isNotEmpty)
          selectedRobotIdProvider.overrideWith((ref) => savedRobotId),
        if (savedPlotId != null && savedPlotId.isNotEmpty)
          configuredPlotIdProvider.overrideWith((ref) => savedPlotId),
      ],
      child: const AgriSenseApp(),
    ),
  );
}

class AgriSenseApp extends ConsumerWidget {
  const AgriSenseApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(authSessionProvider);
    final setupDone = ref.watch(farmSetupDoneProvider);
    return MaterialApp(
      title: 'AgriSense',
      debugShowCheckedModeBanner: false,
      theme: AgriTheme.lightTheme,
      darkTheme: AgriTheme.lightTheme,
      themeMode: ThemeMode.light,
      home: session == null
          ? const LoginScreen()
          : (setupDone ? const MainNavShell() : const FarmSetupScreen()),
    );
  }
}

class MainNavShell extends ConsumerStatefulWidget {
  const MainNavShell({super.key});

  @override
  ConsumerState<MainNavShell> createState() => _MainNavShellState();
}

class _MainNavShellState extends ConsumerState<MainNavShell> {
  final GlobalKey<ScaffoldState> _scaffoldKey = GlobalKey<ScaffoldState>();
  int _selectedIndex = 0;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      requestAppPermissions();
      if (mounted) {
        ref.read(roverSchedulerProvider.notifier).startIfNeeded();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(authSessionProvider);
    final isAdmin = session?.isAdmin ?? false;
    final screens = <Widget>[
      HomeScreen(onOpenDrawer: () => _scaffoldKey.currentState?.openDrawer()),
      const PlotsScreen(),
      const AgriAgentScreen(),
      const AlertsScreen(),
    ];

    return Scaffold(
      key: _scaffoldKey,
      backgroundColor: AgriColors.canvas,
      drawer: Drawer(
        backgroundColor: AgriColors.canvasDeep,
        child: SafeArea(
          child: ListView(
            padding: const EdgeInsets.symmetric(vertical: 8),
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(18, 18, 18, 14),
                child: AgriGlassCard(
                  glow: true,
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Row(
                        children: [
                          AgriGlowRingIcon(size: 42, icon: Icons.eco_outlined),
                          SizedBox(width: 12),
                          AgriBrandWordmark(fontSize: 18),
                        ],
                      ),
                      const SizedBox(height: 12),
                      Text(
                        session?.displayName ?? 'Farmer',
                        style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: AgriColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 6),
                      if (isAdmin && session?.robotId != null)
                        AgriPillBadge(
                          label: '${session!.robotId} • ${session.appId}',
                          icon: Icons.precision_manufacturing_outlined,
                        )
                      else
                        const AgriPillBadge(
                          label: 'Farmer Workspace',
                          icon: Icons.verified_user_outlined,
                        ),
                    ],
                  ),
                ),
              ),
              ListTile(
                leading: const Icon(Icons.auto_awesome_outlined, color: AgriColors.lime),
                title: const Text('AgriSense Smart Agent'),
                subtitle: const Text('Market, yield price & leaf doctor'),
                onTap: () {
                  Navigator.pop(context);
                  Navigator.of(context).push(MaterialPageRoute(builder: (_) => const AgriAgentScreen()));
                },
              ),
              ListTile(
                leading: const Icon(Icons.book_outlined),
                title: const Text('Farm Diary'),
                onTap: () {
                  Navigator.pop(context);
                  Navigator.of(context).push(MaterialPageRoute(builder: (_) => const FarmDiaryScreen()));
                },
              ),
              ListTile(
                leading: const Icon(Icons.public),
                title: const Text('Outbreak Map'),
                onTap: () {
                  Navigator.pop(context);
                  Navigator.of(context).push(MaterialPageRoute(builder: (_) => const OutbreakScreen()));
                },
              ),
              const Divider(indent: 16, endIndent: 16),
              ListTile(
                leading: const Icon(Icons.logout, color: AgriColors.danger),
                title: const Text('Logout', style: TextStyle(color: AgriColors.danger)),
                onTap: () async {
                  Navigator.pop(context);
                  await AppPersistence.clearSession();
                  ref.read(configuredPlotIdProvider.notifier).state = null;
                  ref.read(farmSetupDoneProvider.notifier).state = false;
                  ref.read(authSessionProvider.notifier).state = null;
                },
              ),
            ],
          ),
        ),
      ),
      body: screens[_selectedIndex],
      bottomNavigationBar: SafeArea(
        top: false,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const RoverStatusBar(),
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 0, 14, 10),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(24),
                child: BackdropFilter(
                  filter: ImageFilter.blur(sigmaX: 16, sigmaY: 16),
                  child: Container(
                    decoration: BoxDecoration(
                      color: const Color(0xEBFFFFFF),
                      borderRadius: BorderRadius.circular(24),
                      border: Border.all(color: AgriColors.borderSubtle, width: 1),
                      boxShadow: const [
                        BoxShadow(
                          color: Color(0x140F2417),
                          blurRadius: 20,
                          offset: Offset(0, 6),
                        ),
                      ],
                    ),
                    child: NavigationBar(
                      height: 64,
                      backgroundColor: Colors.transparent,
                      elevation: 0,
                      indicatorColor: AgriColors.okContainer,
                      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
                      selectedIndex: _selectedIndex,
                      onDestinationSelected: (idx) => setState(() => _selectedIndex = idx),
                      destinations: const [
                        NavigationDestination(
                          icon: Icon(Icons.home_outlined, color: AgriColors.textSecondary),
                          selectedIcon: Icon(Icons.home_rounded, color: AgriColors.lime),
                          label: 'Home',
                        ),
                        NavigationDestination(
                          icon: Icon(Icons.map_outlined, color: AgriColors.textSecondary),
                          selectedIcon: Icon(Icons.map_rounded, color: AgriColors.lime),
                          label: 'Plots',
                        ),
                        NavigationDestination(
                          icon: Icon(Icons.auto_awesome_outlined, color: AgriColors.textSecondary),
                          selectedIcon: Icon(Icons.auto_awesome, color: AgriColors.lime),
                          label: 'Agent',
                        ),
                        NavigationDestination(
                          icon: Icon(Icons.notifications_outlined, color: AgriColors.textSecondary),
                          selectedIcon: Icon(Icons.notifications_rounded, color: AgriColors.lime),
                          label: 'Alerts',
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
