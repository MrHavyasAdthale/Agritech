import 'package:flutter/material.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  String _language = 'en';
  bool _voiceReadout = false;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<String>(
            initialValue: _language,
            decoration: const InputDecoration(labelText: 'Language (F16)'),
            items: const [
              DropdownMenuItem(value: 'en', child: Text('English')),
              DropdownMenuItem(value: 'te', child: Text('తెలుగు (Telugu)')),
              DropdownMenuItem(value: 'hi', child: Text('हिन्दी (Hindi)')),
            ],
            onChanged: (v) => setState(() => _language = v ?? 'en'),
          ),
          const SizedBox(height: 12),
          SwitchListTile(
            title: const Text('Voice Readout (flutter_tts)'),
            subtitle: const Text('Read advice and alerts aloud'),
            value: _voiceReadout,
            onChanged: (v) => setState(() => _voiceReadout = v),
          ),
          const ListTile(
            leading: Icon(Icons.sync),
            title: Text('Offline Cache & Sync (F17)'),
            subtitle: Text('Drift SQLite cache active; queued uploads sync when online.'),
          ),
        ],
      ),
    );
  }
}
