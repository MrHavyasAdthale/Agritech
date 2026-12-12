import 'dart:ui';

import 'package:flutter/material.dart';

/// Stitch-aligned Light Agritech color palette (#FFFFFF / #F5F8F6 / #14532D).
class AgriColors {
  AgriColors._();

  static const Color canvas = Color(0xFFFFFFFF);
  static const Color canvasDeep = Color(0xFFF5F8F6);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceElevated = Color(0xFFEBF2ED);
  static const Color slateGreen = Color(0xFFDFEAE3);
  static const Color emeraldGlow = Color(0xFFD5E2D9);

  static const Color lime = Color(0xFF14532D); // Primary forest green
  static const Color limeSoft = Color(0xFF15803D);
  static const Color gold = Color(0xFF2D6A4F); // Secondary deep sage
  static const Color sage = Color(0xFF4B5E52);

  static const Color textPrimary = Color(0xFF0F2417);
  static const Color textSecondary = Color(0xFF4B5E52);

  static const Color borderSubtle = Color(0xFFD5E2D9);
  static const Color borderTopLit = Color(0xFFB7CCBE);
  static const Color borderLime = Color(0x5914532D);

  static const Color danger = Color(0xFF991B1B);
  static const Color dangerContainer = Color(0xFFFEE2E2);
  static const Color warning = Color(0xFF92400E);
  static const Color warningContainer = Color(0xFFFEF3C7);
  static const Color okContainer = Color(0xFFDCFCE7);
}

class AgriTheme {
  AgriTheme._();

  static ThemeData get lightTheme {
    final base = ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      scaffoldBackgroundColor: AgriColors.canvas,
      colorScheme: const ColorScheme.light(
        primary: AgriColors.lime,
        onPrimary: Colors.white,
        primaryContainer: AgriColors.okContainer,
        onPrimaryContainer: Color(0xFF052E16),
        secondary: AgriColors.gold,
        onSecondary: Colors.white,
        surface: AgriColors.surface,
        onSurface: AgriColors.textPrimary,
        error: AgriColors.danger,
        onError: Colors.white,
      ),
    );

    return base.copyWith(
      appBarTheme: const AppBarTheme(
        backgroundColor: Color(0xF2F5F8F6),
        foregroundColor: AgriColors.textPrimary,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: TextStyle(
          color: AgriColors.textPrimary,
          fontSize: 19,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.2,
        ),
        iconTheme: IconThemeData(color: AgriColors.textPrimary, size: 22),
      ),
      cardTheme: CardThemeData(
        color: AgriColors.surface,
        elevation: 0,
        margin: const EdgeInsets.symmetric(vertical: 6),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(18),
          side: const BorderSide(color: AgriColors.borderSubtle, width: 1),
        ),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: AgriColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(20),
          side: const BorderSide(color: AgriColors.borderSubtle, width: 1),
        ),
        titleTextStyle: const TextStyle(
          color: AgriColors.textPrimary,
          fontSize: 18,
          fontWeight: FontWeight.w700,
        ),
      ),
      drawerTheme: const DrawerThemeData(
        backgroundColor: AgriColors.canvasDeep,
        surfaceTintColor: Colors.transparent,
      ),
      dividerTheme: const DividerThemeData(
        color: AgriColors.borderSubtle,
        thickness: 1,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AgriColors.canvasDeep,
        labelStyle: const TextStyle(color: AgriColors.textSecondary, fontSize: 14),
        hintStyle: const TextStyle(color: AgriColors.textSecondary, fontSize: 14),
        prefixIconColor: AgriColors.lime,
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: AgriColors.borderSubtle),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: AgriColors.borderSubtle),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(14),
          borderSide: const BorderSide(color: AgriColors.lime, width: 1.5),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AgriColors.lime,
          foregroundColor: Colors.white,
          disabledBackgroundColor: AgriColors.slateGreen,
          disabledForegroundColor: AgriColors.textSecondary,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          textStyle: const TextStyle(
            fontWeight: FontWeight.w700,
            fontSize: 14,
            letterSpacing: 0.2,
          ),
          shape: const StadiumBorder(),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AgriColors.lime,
          side: const BorderSide(color: AgriColors.borderSubtle),
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          shape: const StadiumBorder(),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: AgriColors.lime,
          textStyle: const TextStyle(fontWeight: FontWeight.w600),
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: AgriColors.surfaceElevated,
        selectedColor: AgriColors.okContainer,
        labelStyle: const TextStyle(
          color: AgriColors.textPrimary,
          fontSize: 12,
          fontWeight: FontWeight.w600,
        ),
        side: const BorderSide(color: AgriColors.borderSubtle),
        shape: const StadiumBorder(),
      ),
      tabBarTheme: const TabBarThemeData(
        labelColor: AgriColors.lime,
        unselectedLabelColor: AgriColors.textSecondary,
        indicatorColor: AgriColors.lime,
        dividerColor: AgriColors.borderSubtle,
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return AgriColors.lime;
            }
            return AgriColors.canvasDeep;
          }),
          foregroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.selected)) {
              return Colors.white;
            }
            return AgriColors.textSecondary;
          }),
          side: WidgetStateProperty.all(
            const BorderSide(color: AgriColors.borderSubtle),
          ),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: AgriColors.textPrimary,
        contentTextStyle: const TextStyle(color: Colors.white),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
        ),
        behavior: SnackBarBehavior.floating,
      ),
      listTileTheme: const ListTileThemeData(
        iconColor: AgriColors.lime,
        textColor: AgriColors.textPrimary,
      ),
    );
  }

  static ThemeData get darkTheme => lightTheme;
}

/// Light Stitch agritech canvas with subtle mint-emerald ambient glows and topographic contours.
class AgriAtmosphericBackground extends StatelessWidget {
  const AgriAtmosphericBackground({
    super.key,
    required this.child,
    this.showContourLines = false,
  });

  final Widget child;
  final bool showContourLines;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: AgriColors.canvas,
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            Color(0xFFEBF2ED),
            AgriColors.canvasDeep,
            AgriColors.canvas,
          ],
          stops: [0.0, 0.38, 1.0],
        ),
      ),
      child: Stack(
        fit: StackFit.expand,
        children: [
          Positioned(
            top: -100,
            left: -70,
            child: IgnorePointer(
              child: Container(
                width: 300,
                height: 300,
                decoration: const BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RadialGradient(
                    colors: [
                      Color(0x2214532D),
                      Colors.transparent,
                    ],
                  ),
                ),
              ),
            ),
          ),
          Positioned(
            top: 40,
            right: -90,
            child: IgnorePointer(
              child: Container(
                width: 260,
                height: 260,
                decoration: const BoxDecoration(
                  shape: BoxShape.circle,
                  gradient: RadialGradient(
                    colors: [
                      Color(0x182D6A4F),
                      Colors.transparent,
                    ],
                  ),
                ),
              ),
            ),
          ),
          if (showContourLines)
            const Positioned.fill(
              child: IgnorePointer(
                child: CustomPaint(painter: _ContourFieldPainter()),
              ),
            ),
          child,
        ],
      ),
    );
  }
}

class _ContourFieldPainter extends CustomPainter {
  const _ContourFieldPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = const Color(0x1414532D)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.0;

    for (var i = 0; i < 5; i++) {
      final yBase = size.height * (0.16 + i * 0.16);
      final path = Path()..moveTo(0, yBase);
      path.cubicTo(
        size.width * 0.28,
        yBase - 34 - i * 4,
        size.width * 0.68,
        yBase + 38 + i * 4,
        size.width,
        yBase - 14,
      );
      canvas.drawPath(path, paint);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

/// Crisp white Stitch card with subtle #D5E2D9 border and soft elevation.
class AgriGlassCard extends StatelessWidget {
  const AgriGlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.margin,
    this.radius = 20,
    this.glow = false,
    this.blur = false,
    this.borderColor,
    this.onTap,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry? margin;
  final double radius;
  final bool glow;
  final bool blur;
  final Color? borderColor;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final decoration = BoxDecoration(
      color: const Color(0xEBFFFFFF),
      borderRadius: BorderRadius.circular(radius),
      border: Border.all(
        color: borderColor ?? (glow ? AgriColors.borderLime : AgriColors.borderSubtle),
        width: 1,
      ),
      boxShadow: [
        BoxShadow(
          color: glow ? const Color(0x1A14532D) : const Color(0x0D0F2417),
          blurRadius: glow ? 20 : 12,
          offset: const Offset(0, 4),
        ),
      ],
    );

    Widget content = Container(
      padding: padding,
      decoration: decoration,
      child: child,
    );

    if (blur) {
      content = ClipRRect(
        borderRadius: BorderRadius.circular(radius),
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: 10, sigmaY: 10),
          child: content,
        ),
      );
    }

    if (onTap != null) {
      content = Material(
        color: Colors.transparent,
        child: InkWell(
          borderRadius: BorderRadius.circular(radius),
          onTap: onTap,
          child: content,
        ),
      );
    }

    if (margin != null) {
      content = Padding(padding: margin!, child: content);
    }

    return content;
  }
}

/// Split two-tone AgriSense wordmark: "AGRI" (deep ink) + "SENSE" (forest green).
class AgriBrandWordmark extends StatelessWidget {
  const AgriBrandWordmark({
    super.key,
    this.fontSize = 24,
    this.showTagline = false,
  });

  final double fontSize;
  final bool showTagline;

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        RichText(
          text: TextSpan(
            style: TextStyle(
              fontSize: fontSize,
              fontWeight: FontWeight.w900,
              letterSpacing: 1.4,
            ),
            children: const [
              TextSpan(
                text: 'AGRI',
                style: TextStyle(color: AgriColors.textPrimary),
              ),
              TextSpan(
                text: 'SENSE',
                style: TextStyle(color: AgriColors.lime),
              ),
            ],
          ),
        ),
        if (showTagline) ...[
          const SizedBox(height: 6),
          const Text(
            'PRECISION AGRICULTURE  •  AUTONOMOUS ROVER',
            style: TextStyle(
              color: AgriColors.textSecondary,
              fontSize: 10,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.6,
            ),
          ),
        ],
      ],
    );
  }
}

/// Concentric rings around a central leaf or sensor icon.
class AgriGlowRingIcon extends StatelessWidget {
  const AgriGlowRingIcon({
    super.key,
    this.icon = Icons.eco_outlined,
    this.size = 68,
    this.accentColor = AgriColors.lime,
  });

  final IconData icon;
  final double size;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: size,
      height: size,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Container(
            width: size,
            height: size,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              border: Border.all(color: accentColor.withValues(alpha: 0.20), width: 1),
            ),
          ),
          Container(
            width: size * 0.78,
            height: size * 0.78,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: accentColor.withValues(alpha: 0.08),
              border: Border.all(color: accentColor.withValues(alpha: 0.35), width: 1),
            ),
          ),
          Container(
            width: size * 0.56,
            height: size * 0.56,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: AgriColors.surfaceElevated,
              border: Border.all(color: accentColor.withValues(alpha: 0.60), width: 1.2),
            ),
            child: Icon(icon, color: accentColor, size: size * 0.28),
          ),
        ],
      ),
    );
  }
}

/// Soft pill badge matching the Stitch UI tags.
class AgriPillBadge extends StatelessWidget {
  const AgriPillBadge({
    super.key,
    required this.label,
    this.color = AgriColors.lime,
    this.icon,
  });

  final String label;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(999),
        border: Border.all(color: color.withValues(alpha: 0.35), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 13, color: color),
            const SizedBox(width: 5),
          ],
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 11,
              fontWeight: FontWeight.w700,
              letterSpacing: 0.4,
            ),
          ),
        ],
      ),
    );
  }
}

/// Circular arrow button (`->`) for cards.
class AgriCircleArrowButton extends StatelessWidget {
  const AgriCircleArrowButton({
    super.key,
    required this.onTap,
    this.size = 36,
    this.highlighted = false,
  });

  final VoidCallback onTap;
  final double size;
  final bool highlighted;

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.transparent,
      child: InkWell(
        customBorder: const CircleBorder(),
        onTap: onTap,
        child: Container(
          width: size,
          height: size,
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: highlighted ? AgriColors.lime : AgriColors.surfaceElevated,
            border: Border.all(
              color: highlighted ? AgriColors.lime : AgriColors.borderSubtle,
              width: 1,
            ),
          ),
          child: Icon(
            Icons.arrow_forward_rounded,
            size: size * 0.48,
            color: highlighted ? Colors.white : AgriColors.textPrimary,
          ),
        ),
      ),
    );
  }
}
