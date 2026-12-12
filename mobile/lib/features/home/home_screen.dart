import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/phase2_models.dart';
import '../../services/api_client.dart';
import '../../services/rover_scheduler.dart';
import '../../theme/agri_theme.dart';
import '../agent/agri_agent_screen.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key, this.onOpenDrawer});

  final VoidCallback? onOpenDrawer;

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  late Future<List<HomeActionCardModel>> _actionsFuture;

  @override
  void initState() {
    super.initState();
    _actionsFuture = ref.read(apiClientProvider).fetchHomeActions();
  }

  @override
  Widget build(BuildContext context) {
    final session = ref.watch(authSessionProvider);
    final robotId = ref.watch(selectedRobotIdProvider);
    final configuredPlotId = ref.watch(configuredPlotIdProvider);
    final patrol = ref.watch(roverSchedulerProvider);

    return Scaffold(
      backgroundColor: AgriColors.canvas,
      body: AgriAtmosphericBackground(
        showContourLines: true,
        child: SafeArea(
          child: Column(
            children: [
              // Stitch Top App Bar
              Container(
                padding: const EdgeInsets.fromLTRB(12, 10, 16, 10),
                decoration: const BoxDecoration(
                  color: Color(0xE6F5F8F6),
                  border: Border(bottom: BorderSide(color: AgriColors.borderSubtle)),
                ),
                child: Row(
                  children: [
                    if (widget.onOpenDrawer != null)
                      Container(
                        decoration: BoxDecoration(
                          color: Colors.white,
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(color: AgriColors.borderSubtle),
                        ),
                        child: IconButton(
                          icon: const Icon(Icons.menu_rounded, color: AgriColors.textPrimary),
                          onPressed: widget.onOpenDrawer,
                        ),
                      ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            patrol.currentPlotName != 'Initializing...'
                                ? patrol.currentPlotName
                                : (session?.displayName ?? 'My Farm'),
                            overflow: TextOverflow.ellipsis,
                            style: const TextStyle(
                              color: AgriColors.textPrimary,
                              fontSize: 17,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          Text(
                            'Connected: $robotId',
                            style: const TextStyle(
                              color: AgriColors.textSecondary,
                              fontSize: 12,
                            ),
                          ),
                        ],
                      ),
                    ),
                    AgriPillBadge(
                      label: robotId,
                      icon: Icons.precision_manufacturing_outlined,
                    ),
                  ],
                ),
              ),
              Expanded(
                child: FutureBuilder<List<HomeActionCardModel>>(
                  future: _actionsFuture,
                  builder: (context, snap) {
                    if (snap.connectionState == ConnectionState.waiting) {
                      return const Center(
                        child: CircularProgressIndicator(color: AgriColors.lime),
                      );
                    }
                    if (snap.hasError || !snap.hasData) {
                      return Center(
                        child: Padding(
                          padding: const EdgeInsets.all(24),
                          child: AgriGlassCard(
                            child: Text(
                              'Unable to load actions: ${snap.error}',
                              style: const TextStyle(color: AgriColors.textSecondary),
                            ),
                          ),
                        ),
                      );
                    }
                    final allCards = snap.data!;
                    final cards = configuredPlotId != null
                        ? allCards.where((c) => c.plotId == configuredPlotId).toList()
                        : allCards;

                    return ListView(
                      padding: const EdgeInsets.fromLTRB(16, 14, 16, 24),
                      children: [
                        // Stitch Soil & Crop Overview Hero Card
                        AgriGlassCard(
                          glow: true,
                          radius: 24,
                          padding: const EdgeInsets.all(18),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  const AgriPillBadge(
                                    label: 'Overall Health: Good',
                                    icon: Icons.eco_outlined,
                                  ),
                                  const Spacer(),
                                  AgriPillBadge(
                                    label: patrol.isPatrolling ? 'ROVER ACTIVE' : 'LIVE SYNC',
                                    color: AgriColors.gold,
                                  ),
                                ],
                              ),
                              const SizedBox(height: 12),
                              const Text(
                                'Soil & Crop Overview',
                                style: TextStyle(
                                  fontSize: 21,
                                  fontWeight: FontWeight.w700,
                                  color: AgriColors.textPrimary,
                                ),
                              ),
                              const SizedBox(height: 14),
                              Row(
                                children: [
                                  Expanded(
                                    child: _overviewTile(
                                      'Moisture',
                                      patrol.latestMoisture != null
                                          ? '${patrol.latestMoisture!.toStringAsFixed(0)}%'
                                          : '--',
                                      AgriColors.lime,
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: _overviewTile(
                                      'Soil pH',
                                      patrol.latestPh != null
                                          ? patrol.latestPh!.toStringAsFixed(1)
                                          : '--',
                                      AgriColors.textPrimary,
                                    ),
                                  ),
                                  const SizedBox(width: 8),
                                  Expanded(
                                    child: _overviewTile(
                                      'Soil Temp',
                                      patrol.latestTemp != null
                                          ? '${patrol.latestTemp!.toStringAsFixed(0)}°C'
                                          : '--',
                                      AgriColors.gold,
                                    ),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 14),
                        AgriGlassCard(
                          glow: true,
                          padding: const EdgeInsets.all(14),
                          child: Material(
                            type: MaterialType.transparency,
                            child: ListTile(
                              contentPadding: EdgeInsets.zero,
                              leading: const AgriGlowRingIcon(size: 44, icon: Icons.auto_awesome),
                              title: const Text(
                                'AgriSense Smart Agent',
                                style: TextStyle(fontWeight: FontWeight.w700, color: AgriColors.textPrimary),
                              ),
                              subtitle: const Text(
                                'Market rate, yield price prediction, plain rover summary & leaf disease control',
                                style: TextStyle(fontSize: 12.5, color: AgriColors.textSecondary),
                              ),
                              trailing: const Icon(Icons.arrow_forward_ios_rounded, size: 16, color: AgriColors.lime),
                              onTap: () => Navigator.of(context).push(
                                MaterialPageRoute(builder: (_) => const AgriAgentScreen()),
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(height: 18),
                        if (patrol.recommendations.isNotEmpty) ...[
                          const Padding(
                            padding: EdgeInsets.symmetric(horizontal: 4),
                            child: Text(
                              'ROVER RECOMMENDATIONS',
                              style: TextStyle(
                                color: AgriColors.textSecondary,
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                letterSpacing: 1.4,
                              ),
                            ),
                          ),
                          const SizedBox(height: 10),
                          for (final rec in patrol.recommendations)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 10),
                              child: AgriGlassCard(
                                padding: const EdgeInsets.all(14),
                                child: Row(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Icon(
                                      rec['severity'] == 'warn'
                                          ? Icons.warning_amber_rounded
                                          : Icons.check_circle_outline,
                                      color: rec['severity'] == 'warn'
                                          ? AgriColors.warning
                                          : AgriColors.lime,
                                      size: 22,
                                    ),
                                    const SizedBox(width: 12),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          Text(
                                            rec['title'] ?? 'Recommendation',
                                            style: const TextStyle(
                                              color: AgriColors.textPrimary,
                                              fontSize: 14,
                                              fontWeight: FontWeight.w700,
                                            ),
                                          ),
                                          const SizedBox(height: 4),
                                          Text(
                                            rec['detail'] ?? '',
                                            style: const TextStyle(
                                              color: AgriColors.textSecondary,
                                              fontSize: 12.5,
                                              height: 1.35,
                                            ),
                                          ),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          const SizedBox(height: 8),
                        ],
                        const Padding(
                          padding: EdgeInsets.symmetric(horizontal: 4),
                          child: Text(
                            'TODAY\'S FIELD ACTIONS',
                            style: TextStyle(
                              color: AgriColors.textSecondary,
                              fontSize: 11,
                              fontWeight: FontWeight.w700,
                              letterSpacing: 1.4,
                            ),
                          ),
                        ),
                        const SizedBox(height: 10),
                        if (cards.isEmpty)
                          const AgriGlassCard(
                            child: Text(
                              'No plot configured yet.',
                              style: TextStyle(color: AgriColors.textSecondary),
                            ),
                          )
                        else
                          ...cards.map((c) => _buildActionCard(c)),
                      ],
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _overviewTile(String label, String value, Color accent) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
      decoration: BoxDecoration(
        color: AgriColors.surfaceElevated,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        children: [
          Text(
            label,
            style: const TextStyle(
              color: AgriColors.textSecondary,
              fontSize: 11.5,
            ),
          ),
          const SizedBox(height: 4),
          Text(
            value,
            style: TextStyle(
              color: accent,
              fontSize: 18,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildActionCard(HomeActionCardModel c) {
    final hasAlert = c.topAlert != null;
    return AgriGlassCard(
      margin: const EdgeInsets.only(bottom: 12),
      glow: hasAlert,
      borderColor: hasAlert ? AgriColors.warning.withValues(alpha: 0.35) : null,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              AgriPillBadge(
                label: c.crop.toUpperCase(),
                icon: Icons.grass_outlined,
                color: AgriColors.lime,
              ),
              const Spacer(),
              Icon(
                hasAlert ? Icons.warning_amber_rounded : Icons.check_circle_outline,
                size: 18,
                color: hasAlert ? AgriColors.warning : AgriColors.lime,
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text(
            c.plotName,
            style: const TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: AgriColors.textPrimary,
            ),
          ),
          const SizedBox(height: 6),
          Row(
            children: [
              const Icon(Icons.water_drop_outlined, size: 16, color: AgriColors.limeSoft),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  'Irrigation: ${c.irrigationAction} (${c.amountMm.toStringAsFixed(1)} mm)',
                  style: const TextStyle(color: AgriColors.textSecondary, fontSize: 13.5),
                ),
              ),
            ],
          ),
          if (hasAlert) ...[
            const SizedBox(height: 10),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: AgriColors.dangerContainer,
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: AgriColors.danger.withValues(alpha: 0.25)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.notifications_active_outlined, size: 16, color: AgriColors.danger),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      c.topAlert!.message,
                      style: const TextStyle(
                        color: AgriColors.danger,
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
