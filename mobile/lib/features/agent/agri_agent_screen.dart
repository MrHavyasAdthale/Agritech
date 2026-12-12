import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/api_client.dart';
import '../../theme/agri_theme.dart';

class AgriAgentScreen extends ConsumerStatefulWidget {
  const AgriAgentScreen({super.key});

  @override
  ConsumerState<AgriAgentScreen> createState() => _AgriAgentScreenState();
}

class _AgriAgentScreenState extends ConsumerState<AgriAgentScreen> {
  final _questionCtrl = TextEditingController();
  Map<String, dynamic>? _brief;
  String? _answer;
  bool _loading = true;
  bool _scanningLeaf = false;
  bool _asking = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadBrief();
  }

  @override
  void dispose() {
    _questionCtrl.dispose();
    super.dispose();
  }

  Future<String?> _resolvePlotId() async {
    final configured = ref.read(configuredPlotIdProvider);
    if (configured != null && configured.isNotEmpty) return configured;
    final plots = await ref.read(plotsProvider.future);
    return plots.isNotEmpty ? plots.first.id : null;
  }

  Future<void> _loadBrief() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final plotId = await _resolvePlotId();
      if (plotId == null) {
        if (mounted) setState(() => _error = 'No plot configured yet.');
        return;
      }
      final data = await ref.read(apiClientProvider).fetchAgentBrief(plotId);
      if (mounted) setState(() => _brief = data);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _captureRoverLeaf() async {
    setState(() {
      _scanningLeaf = true;
      _error = null;
    });
    try {
      final plotId = await _resolvePlotId();
      if (plotId == null) return;
      final robotId = ref.read(selectedRobotIdProvider);
      await ref.read(apiClientProvider).captureRoverLeafScan(plotId, robotId: robotId);
      await _loadBrief();
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _scanningLeaf = false);
    }
  }

  Future<void> _ask([String? preset]) async {
    final q = (preset ?? _questionCtrl.text).trim();
    if (q.isEmpty) return;
    if (preset != null) _questionCtrl.text = preset;
    setState(() {
      _asking = true;
      _error = null;
    });
    try {
      final plotId = await _resolvePlotId();
      if (plotId == null) return;
      final res = await ref.read(apiClientProvider).askAgent(plotId, q);
      if (mounted) {
        setState(() {
          _answer = res['answer']?.toString();
          if (res['brief'] is Map<String, dynamic>) {
            _brief = res['brief'] as Map<String, dynamic>;
          }
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _asking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final mkt = (_brief?['market_forecast'] as Map<String, dynamic>?) ?? {};
    final leaf = (_brief?['leaf_health_report'] as Map<String, dynamic>?) ?? {};
    final meds = (leaf['medications'] as List<dynamic>?) ?? const [];

    return Scaffold(
      backgroundColor: AgriColors.canvas,
      appBar: AppBar(
        title: const Text('AgriSense Smart Agent'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: _loadBrief,
            tooltip: 'Refresh Agent Brief',
          ),
        ],
      ),
      body: AgriAtmosphericBackground(
        showContourLines: true,
        child: _loading && _brief == null
            ? const Center(child: CircularProgressIndicator(color: AgriColors.lime))
            : ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (_error != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: AgriGlassCard(
                        padding: const EdgeInsets.all(12),
                        child: Text(_error!, style: const TextStyle(color: AgriColors.danger)),
                      ),
                    ),

                  // 1. Plain-language Rover Summary
                  AgriGlassCard(
                    glow: true,
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const AgriPillBadge(label: 'ROVER VOICE BRIEF', icon: Icons.record_voice_over),
                            const Spacer(),
                            Text(
                              '${_brief?['crop'] ?? ''}',
                              style: const TextStyle(
                                color: AgriColors.lime,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Text(
                          (_brief?['plain_language_summary'] ?? 'Waiting for rover data...').toString(),
                          style: const TextStyle(
                            color: AgriColors.textPrimary,
                            fontSize: 14.5,
                            height: 1.45,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 2. Market Rate & Yield Price Prediction
                  AgriGlassCard(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const AgriPillBadge(label: 'MARKET & YIELD FORECAST', icon: Icons.trending_up),
                            const Spacer(),
                            AgriPillBadge(
                              label: (mkt['trend'] ?? 'stable').toString().toUpperCase(),
                              color: mkt['trend'] == 'rising' ? AgriColors.lime : AgriColors.gold,
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: _priceTile(
                                'Today\'s Rate',
                                '₹${(mkt['current_rate'] ?? '--')}',
                                '${mkt['unit'] ?? '₹/qtl'}',
                                AgriColors.textPrimary,
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: _priceTile(
                                'At Yield (~${mkt['harvest_window_days'] ?? 40}d)',
                                '₹${(mkt['predicted_yield_price'] ?? '--')}',
                                'Est. ₹${mkt['predicted_low'] ?? '--'}–₹${mkt['predicted_high'] ?? '--'}',
                                AgriColors.lime,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Text(
                          (mkt['plain_advice'] ?? '').toString(),
                          style: const TextStyle(
                            color: AgriColors.textSecondary,
                            fontSize: 13,
                            height: 1.4,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 3. Rover Leaf Photo & Early-Stage Medication + Fertilizer
                  AgriGlassCard(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            const AgriPillBadge(label: 'ROVER LEAF DOCTOR', icon: Icons.camera_alt_outlined),
                            const Spacer(),
                            if (leaf['has_scan'] == true)
                              AgriPillBadge(
                                label: (leaf['stage'] ?? 'Checked').toString(),
                                color: leaf['is_healthy'] == true ? AgriColors.lime : AgriColors.warning,
                              ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Text(
                          (leaf['plain_summary'] ?? '').toString(),
                          style: const TextStyle(
                            color: AgriColors.textPrimary,
                            fontSize: 14,
                            height: 1.4,
                          ),
                        ),
                        if (meds.isNotEmpty) ...[
                          const SizedBox(height: 10),
                          const Text(
                            'Early-Stage Medication:',
                            style: TextStyle(fontWeight: FontWeight.w700, color: AgriColors.textPrimary),
                          ),
                          const SizedBox(height: 4),
                          for (final m in meds)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 3),
                              child: Text('• $m', style: const TextStyle(color: AgriColors.textSecondary, fontSize: 13)),
                            ),
                        ],
                        if ((leaf['recommended_fertilizer'] ?? '').toString().isNotEmpty) ...[
                          const SizedBox(height: 10),
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: AgriColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Text(
                                  'Fertilizer to Control Disease Early:',
                                  style: TextStyle(fontWeight: FontWeight.w700, color: AgriColors.lime, fontSize: 13),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  leaf['recommended_fertilizer'].toString(),
                                  style: const TextStyle(color: AgriColors.textPrimary, fontSize: 13, height: 1.35),
                                ),
                              ],
                            ),
                          ),
                        ],
                        const SizedBox(height: 12),
                        SizedBox(
                          width: double.infinity,
                          child: FilledButton.icon(
                            onPressed: _scanningLeaf ? null : _captureRoverLeaf,
                            icon: _scanningLeaf
                                ? const SizedBox(
                                    width: 16,
                                    height: 16,
                                    child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                  )
                                : const Icon(Icons.photo_camera_outlined),
                            label: Text(_scanningLeaf ? 'Rover Capturing Leaf...' : 'Rover Capture Leaf Photo'),
                          ),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),

                  // 4. Ask the Agent
                  AgriGlassCard(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Ask AgriSense Agent',
                          style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15, color: AgriColors.textPrimary),
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: [
                            ActionChip(
                              label: const Text('Yield price prediction?'),
                              onPressed: () => _ask('What is the predicted price at yield?'),
                            ),
                            ActionChip(
                              label: const Text('Leaf disease & fertilizer?'),
                              onPressed: () => _ask('What medication and fertilizer for leaf disease?'),
                            ),
                            ActionChip(
                              label: const Text('How is my soil?'),
                              onPressed: () => _ask('How is my soil from rover readings?'),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _questionCtrl,
                                decoration: const InputDecoration(
                                  hintText: 'Ask in simple words...',
                                  isDense: true,
                                ),
                                onSubmitted: (_) => _ask(),
                              ),
                            ),
                            const SizedBox(width: 8),
                            FilledButton(
                              onPressed: _asking ? null : () => _ask(),
                              child: _asking
                                  ? const SizedBox(
                                      width: 16,
                                      height: 16,
                                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                                    )
                                  : const Text('Ask'),
                            ),
                          ],
                        ),
                        if (_answer != null) ...[
                          const SizedBox(height: 12),
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: AgriColors.surfaceElevated,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: Text(
                              _answer!,
                              style: const TextStyle(color: AgriColors.textPrimary, fontSize: 13.5, height: 1.45),
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ],
              ),
      ),
    );
  }

  Widget _priceTile(String label, String value, String sub, Color accent) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AgriColors.surfaceElevated,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: const TextStyle(color: AgriColors.textSecondary, fontSize: 11.5)),
          const SizedBox(height: 4),
          Text(value, style: TextStyle(color: accent, fontSize: 20, fontWeight: FontWeight.w800)),
          Text(sub, style: const TextStyle(color: AgriColors.textSecondary, fontSize: 11)),
        ],
      ),
    );
  }
}
