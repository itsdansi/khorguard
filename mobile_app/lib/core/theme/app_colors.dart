import 'package:flutter/material.dart';

/// Palette taken from the Khor Guard shield mark: a circuit-traced shield that
/// runs deep blue at the base through cyan into mint at the top right.
class AppColors {
  AppColors._();

  // Brand gradient stops, in the order they appear in the logo.
  static const Color brandDeep = Color(0xFF1340C4);
  static const Color brandBlue = Color(0xFF1E6FE8);
  static const Color brandCyan = Color(0xFF00B8E6);
  static const Color brandMint = Color(0xFF12E09A);

  /// The full three-stop sweep. Used on primary buttons and the scan ring.
  static const LinearGradient brandGradient = LinearGradient(
    begin: Alignment.bottomLeft,
    end: Alignment.topRight,
    colors: <Color>[brandDeep, brandCyan, brandMint],
  );

  /// A shorter two-stop version for small surfaces where the mint would be lost.
  static const LinearGradient brandGradientShort = LinearGradient(
    begin: Alignment.centerLeft,
    end: Alignment.centerRight,
    colors: <Color>[brandBlue, brandCyan],
  );

  // Surfaces.
  static const Color background = Color(0xFF060E1C);
  static const Color surface = Color(0xFF0D1A2E);
  static const Color card = Color(0xFF122339);
  static const Color cardElevated = Color(0xFF17304C);
  static const Color border = Color(0xFF1E3450);

  // Text.
  static const Color textPrimary = Color(0xFFE8F0FA);
  static const Color textSecondary = Color(0xFF8FA6C4);
  static const Color textMuted = Color(0xFF5B7599);

  // Status.
  static const Color healthy = Color(0xFF12E09A);
  static const Color atRisk = Color(0xFFFFB020);
  static const Color sick = Color(0xFFFF4D6A);
  static const Color info = Color(0xFF00B8E6);

  /// Colour for a health status string coming back from the API.
  static Color forStatus(String status) {
    switch (status.toLowerCase()) {
      case 'healthy':
        return healthy;
      case 'at_risk':
        return atRisk;
      case 'sick':
        return sick;
      default:
        return textSecondary;
    }
  }

  /// Colour for an alert severity string.
  static Color forSeverity(String severity) {
    switch (severity.toLowerCase()) {
      case 'critical':
        return sick;
      case 'warning':
        return atRisk;
      default:
        return info;
    }
  }
}
