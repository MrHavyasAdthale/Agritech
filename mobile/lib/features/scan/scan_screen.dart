import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/local_db.dart';
import '../../models/phase3_models.dart';
import '../../services/api_client.dart';

class ScanScreen extends ConsumerStatefulWidget {
  const ScanScreen({super.key});

  @override
  ConsumerState<ScanScreen> createState() => _ScanScreenState();
}

class _ScanScreenState extends ConsumerState<ScanScreen> {
  Map<String, OfflineDiseaseEntry> _offlineDb = {};
  String _selectedPlotId = 'PLOT-001';
  String _selectedLabel = 'Tomato___Early_blight';
  double _confidence = 0.88;
  ScanResultModel? _lastResult;
  String? _syncStatus;

  @override
  void initState() {
    super.initState();
    _loadOfflineBundle();
  }

  Future<void> _loadOfflineBundle() async {
    final raw = await rootBundle.loadString('assets/offline_disease_info.json');
    final map = jsonDecode(raw) as Map<String, dynamic>;
    if (!mounted) return;
    setState(() {
      _offlineDb = map.map((k, v) => MapEntry(k, OfflineDiseaseEntry.fromJson(v as Map<String, dynamic>)));
    });
  }

  Future<void> _runScan() async {
    final isUncertain = _confidence < 0.60;
    ScanResultModel result = ScanResultModel(
      label: _selectedLabel,
      confidence: _confidence,
      isUncertain: isUncertain,
      uncertaintyMessage: isUncertain ? 'Uncertain result. Please consult an agriculture expert.' : null,
    );

    String status = 'Saved offline';
    try {
      result = await ref.read(apiClientProvider).syncObservation(
            plotId: _selectedPlotId,
            label: _selectedLabel,
            confidence: _confidence,
          );
      status = 'Synced online (ChromaDB details loaded)';
    } catch (_) {
      final cache = await OfflineCacheStore.instance();
      await cache.enqueueSync('observation', {
        'plot_id': _selectedPlotId,
        'predicted_label': _selectedLabel,
        'confidence': _confidence,
      });
      status = 'Offline mode: saved locally and queued for sync.';
    }

    if (mounted) {
      setState(() {
        _lastResult = result;
        _syncStatus = status;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final info = _offlineDb[_selectedLabel];

    return Scaffold(
      appBar: AppBar(title: const Text('Scan Leaf (AI)')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<String>(
            initialValue: _selectedPlotId,
            decoration: const InputDecoration(labelText: 'Plot'),
            items: const [
              DropdownMenuItem(value: 'PLOT-001', child: Text('PLOT-001 (North Paddy)')),
              DropdownMenuItem(value: 'PLOT-002', child: Text('PLOT-002 (East Tomato)')),
              DropdownMenuItem(value: 'PLOT-003', child: Text('PLOT-003 (South Groundnut)')),
            ],
            onChanged: (v) => setState(() => _selectedPlotId = v ?? 'PLOT-001'),
          ),
          const SizedBox(height: 12),
          if (_offlineDb.isNotEmpty)
            DropdownButtonFormField<String>(
              initialValue: _selectedLabel,
              decoration: const InputDecoration(labelText: 'Detected / Sample Class'),
              items: _offlineDb.keys
                  .map((k) => DropdownMenuItem(value: k, child: Text(_offlineDb[k]!.diseaseName)))
                  .toList(),
              onChanged: (v) => setState(() => _selectedLabel = v ?? _selectedLabel),
            ),
          const SizedBox(height: 12),
          Text('Simulated TFLite Confidence: ${(_confidence * 100).toStringAsFixed(0)}%'),
          Slider(
            value: _confidence,
            min: 0.30,
            max: 0.98,
            onChanged: (v) => setState(() => _confidence = v),
          ),
          ElevatedButton.icon(
            style: ElevatedButton.styleFrom(minimumSize: const Size.fromHeight(48)),
            icon: const Icon(Icons.camera_alt),
            label: const Text('Analyze Leaf & Save to Plot'),
            onPressed: _runScan,
          ),
          if (_syncStatus != null) ...[
            const SizedBox(height: 12),
            Text(_syncStatus!, style: const TextStyle(fontWeight: FontWeight.w500)),
          ],
          if (_lastResult != null) ...[
            const SizedBox(height: 12),
            if (_lastResult!.isUncertain)
              Card(
                color: Colors.amber.shade100,
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        _lastResult!.uncertaintyMessage ?? '',
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 6),
                      const Text('Top 3 possibilities:'),
                      for (final key in _offlineDb.keys.take(3)) Text('• ${_offlineDb[key]!.diseaseName}'),
                    ],
                  ),
                ),
              )
            else if (info != null)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${info.diseaseName} (${(_lastResult!.confidence * 100).toStringAsFixed(0)}%)',
                        style: const TextStyle(fontSize: 17, fontWeight: FontWeight.bold),
                      ),
                      const SizedBox(height: 6),
                      Text('Symptoms: ${info.symptoms}'),
                      const SizedBox(height: 8),
                      const Text('Organic / Non-chemical First:', style: TextStyle(fontWeight: FontWeight.w600)),
                      for (final step in info.organicManagement) Text('• $step'),
                      if (info.chemicalManagement.isNotEmpty) ...[
                        const SizedBox(height: 6),
                        const Text('Chemical (Per Label):', style: TextStyle(fontWeight: FontWeight.w600)),
                        for (final step in info.chemicalManagement) Text('• $step'),
                      ],
                      const SizedBox(height: 8),
                      Text('Safety: ${info.safetyNotes}'),
                      if (_lastResult!.syncedOnline && _lastResult!.moreDetailsChunks.isNotEmpty) ...[
                        const Divider(),
                        const Text('More details (Online):', style: TextStyle(fontWeight: FontWeight.bold)),
                        for (final c in _lastResult!.moreDetailsChunks) Text('• $c'),
                        Text('Source: ${_lastResult!.moreDetailsSource ?? info.sourceName}'),
                      ],
                    ],
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}
