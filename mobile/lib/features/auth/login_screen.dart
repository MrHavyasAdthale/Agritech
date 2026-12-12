import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../services/api_client.dart';
import '../../services/app_persistence.dart';
import '../../theme/agri_theme.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  bool _loading = false;
  bool _sendingOtp = false;
  String? _otpNotice;
  Map<String, dynamic>? _foundProfile;
  String? _error;

  String _language = 'en';
  final _nameCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController(text: '+91');
  final _otpCtrl = TextEditingController();

  static const _copy = <String, Map<String, String>>{
    'en': {
      'tagline': 'Sustainable Farming for Generations Ahead.',
      'name': 'Your Name (Rover Name)',
      'phone': 'Phone Number',
      'getOtp': 'Get OTP',
      'otp': 'Enter 6-digit OTP',
      'cta': 'Explore Your Farm',
    },
    'te': {
      'tagline': 'భవిష్యత్ తరాల కోసం స్థిరమైన వ్యవసాయం.',
      'name': 'మీ పేరు (రోవర్ పేరు)',
      'phone': 'ఫోన్ నంబర్',
      'getOtp': 'OTP పొందండి',
      'otp': '6-అంకెల OTP నమోదు చేయండి',
      'cta': 'మీ పొలాన్ని చూడండి',
    },
    'hi': {
      'tagline': 'आने वाली पीढ़ियों के लिए टिकाऊ खेती।',
      'name': 'आपका नाम (रोवर का नाम)',
      'phone': 'फ़ोन नंबर',
      'getOtp': 'OTP प्राप्त करें',
      'otp': '6-अंकीय OTP दर्ज करें',
      'cta': 'अपने खेत का अन्वेषण करें',
    },
  };

  @override
  void dispose() {
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    _otpCtrl.dispose();
    super.dispose();
  }

  Future<void> _lookupPhone(String phone) async {
    final digits = phone.replaceAll(RegExp(r'\D'), '');
    if (digits.length < 10) return;
    try {
      final info = await ref.read(apiClientProvider).lookupUserByPhone(phone.trim());
      if (!mounted) return;
      if (info['found'] == true) {
        setState(() {
          _foundProfile = info;
          if (_nameCtrl.text.trim().isEmpty && (info['name'] ?? '').toString().isNotEmpty) {
            _nameCtrl.text = info['name'].toString();
          }
        });
      } else {
        setState(() => _foundProfile = null);
      }
    } catch (_) {}
  }

  Future<void> _requestOtp() async {
    final phone = _phoneCtrl.text.trim();
    if (phone.length < 10) {
      setState(() => _error = 'Please enter a valid phone number first.');
      return;
    }
    setState(() {
      _sendingOtp = true;
      _error = null;
      _otpNotice = null;
    });
    await _lookupPhone(phone);
    try {
      final res = await ref.read(apiClientProvider).requestUserOtp(phone: phone);
      final devOtp = res['dev_otp']?.toString();
      final msg = (res['message'] ?? 'OTP sent.').toString();
      if (mounted) {
        setState(() {
          _otpNotice = devOtp != null && devOtp.isNotEmpty
              ? '$msg\nYour OTP: $devOtp'
              : msg;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _sendingOtp = false);
    }
  }

  Future<void> _submit() async {
    final name = _nameCtrl.text.trim();
    if (name.isEmpty) {
      setState(() => _error = 'Please enter your name (it will be assigned to your rover).');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final api = ref.read(apiClientProvider);
      final AuthSession session = await api.loginUser(
        name: name,
        phone: _phoneCtrl.text.trim(),
        otp: _otpCtrl.text.trim(),
        language: _language,
      );
      final roverName = session.robotId ?? 'ROV-${name.toUpperCase()}';
      final isReturningUser = session.setupDone && session.configuredPlotId != null;
      ref.read(selectedRobotIdProvider.notifier).state = roverName;
      ref.read(configuredPlotIdProvider.notifier).state = session.configuredPlotId;
      ref.read(farmSetupDoneProvider.notifier).state = isReturningUser;
      await AppPersistence.saveAuthSession(session);
      await AppPersistence.saveSetup(
        setupDone: isReturningUser,
        robotId: roverName,
        plotId: session.configuredPlotId,
      );
      ref.read(authSessionProvider.notifier).state = session;
    } catch (e) {
      if (mounted) setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = _copy[_language] ?? _copy['en']!;

    return Scaffold(
      backgroundColor: AgriColors.canvas,
      body: AgriAtmosphericBackground(
        showContourLines: true,
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    // Top-right Stitch pill language selector
                    Align(
                      alignment: Alignment.centerRight,
                      child: Container(
                        padding: const EdgeInsets.all(4),
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.9),
                          borderRadius: BorderRadius.circular(999),
                          border: Border.all(color: AgriColors.borderSubtle),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            _langPill('en', 'EN'),
                            _langPill('te', 'తెలుగు'),
                            _langPill('hi', 'हिन्दी'),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(height: 22),

                    const AgriGlowRingIcon(size: 76, icon: Icons.eco_outlined),
                    const SizedBox(height: 14),
                    const AgriBrandWordmark(fontSize: 32, showTagline: true),
                    const SizedBox(height: 10),
                    Text(
                      t['tagline']!,
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        fontSize: 14.5,
                        color: AgriColors.textSecondary,
                        height: 1.4,
                      ),
                    ),
                    const SizedBox(height: 22),

                    AgriGlassCard(
                      blur: true,
                      glow: true,
                      radius: 24,
                      padding: const EdgeInsets.all(22),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          TextField(
                            controller: _nameCtrl,
                            textCapitalization: TextCapitalization.words,
                            decoration: InputDecoration(
                              labelText: t['name'],
                              prefixIcon: const Icon(Icons.person_outline),
                            ),
                          ),
                          const SizedBox(height: 14),
                          Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Expanded(
                                child: TextField(
                                  controller: _phoneCtrl,
                                  keyboardType: TextInputType.phone,
                                  onChanged: _lookupPhone,
                                  decoration: InputDecoration(
                                    labelText: t['phone'],
                                    prefixIcon: const Icon(Icons.phone_outlined),
                                  ),
                                ),
                              ),
                              const SizedBox(width: 8),
                              SizedBox(
                                height: 54,
                                child: OutlinedButton(
                                  onPressed: _sendingOtp ? null : _requestOtp,
                                  style: OutlinedButton.styleFrom(
                                    foregroundColor: AgriColors.lime,
                                    side: const BorderSide(color: AgriColors.lime),
                                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                                    padding: const EdgeInsets.symmetric(horizontal: 14),
                                  ),
                                  child: _sendingOtp
                                      ? const SizedBox(
                                          width: 16,
                                          height: 16,
                                          child: CircularProgressIndicator(strokeWidth: 2, color: AgriColors.lime),
                                        )
                                      : Text(
                                          t['getOtp']!,
                                          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                                        ),
                                ),
                              ),
                            ],
                          ),
                          if (_foundProfile != null && _foundProfile!['found'] == true) ...[
                            const SizedBox(height: 10),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                              decoration: BoxDecoration(
                                color: AgriColors.surfaceElevated,
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(color: AgriColors.lime.withValues(alpha: 0.35)),
                              ),
                              child: Text(
                                _foundProfile!['setup_done'] == true
                                    ? 'Welcome back, ${_foundProfile!['name']}! Found saved plot "${(_foundProfile!['plot'] as Map?)?['name'] ?? ''}" & rover "${_foundProfile!['rover_id'] ?? ''}" — Page 2 will be skipped.'
                                    : 'Found profile for ${_foundProfile!['name']} (${_foundProfile!['rover_id'] ?? 'no rover yet'}).',
                                style: const TextStyle(
                                  color: AgriColors.textPrimary,
                                  fontWeight: FontWeight.w600,
                                  fontSize: 12.5,
                                ),
                              ),
                            ),
                          ],
                          if (_otpNotice != null) ...[
                            const SizedBox(height: 10),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                              decoration: BoxDecoration(
                                color: AgriColors.okContainer,
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(color: AgriColors.lime.withValues(alpha: 0.35)),
                              ),
                              child: Text(
                                _otpNotice!,
                                style: const TextStyle(
                                  color: AgriColors.lime,
                                  fontWeight: FontWeight.w600,
                                  fontSize: 12.5,
                                ),
                              ),
                            ),
                          ],
                          const SizedBox(height: 14),
                          TextField(
                            controller: _otpCtrl,
                            keyboardType: TextInputType.number,
                            decoration: InputDecoration(
                              labelText: t['otp'],
                              prefixIcon: const Icon(Icons.lock_outline),
                            ),
                          ),
                          if (_error != null) ...[
                            const SizedBox(height: 12),
                            Container(
                              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                              decoration: BoxDecoration(
                                color: AgriColors.dangerContainer,
                                borderRadius: BorderRadius.circular(12),
                                border: Border.all(color: AgriColors.danger.withValues(alpha: 0.4)),
                              ),
                              child: Text(
                                _error!,
                                style: const TextStyle(
                                  color: AgriColors.danger,
                                  fontWeight: FontWeight.w600,
                                  fontSize: 13,
                                ),
                              ),
                            ),
                          ],
                          const SizedBox(height: 18),
                          ElevatedButton(
                            style: ElevatedButton.styleFrom(
                              minimumSize: const Size.fromHeight(52),
                              backgroundColor: AgriColors.lime,
                              foregroundColor: Colors.white,
                            ),
                            onPressed: _loading ? null : _submit,
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Text(_loading ? 'Signing in...' : t['cta']!),
                                const SizedBox(width: 8),
                                const Icon(Icons.arrow_forward_rounded, size: 19),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 20),
                    const Text(
                      'Offline-capable · Solar Rover Ready · EN / TE / HI',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: AgriColors.textSecondary,
                        fontSize: 12,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _langPill(String code, String label) {
    final active = _language == code;
    return GestureDetector(
      onTap: () => setState(() => _language = code),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: active ? AgriColors.lime : Colors.transparent,
          borderRadius: BorderRadius.circular(999),
        ),
        child: Text(
          label,
          style: TextStyle(
            color: active ? Colors.white : AgriColors.textSecondary,
            fontSize: 12,
            fontWeight: FontWeight.w600,
          ),
        ),
      ),
    );
  }
}
