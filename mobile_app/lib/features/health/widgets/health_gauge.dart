import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../../../core/theme/app_colors.dart';

/// Arc gauge for the 0-100 flock health score.
class HealthGauge extends StatelessWidget {
  const HealthGauge({
    super.key,
    required this.score,
    required this.status,
    this.size = 180,
  });

  final double score;
  final String status;
  final double size;

  @override
  Widget build(BuildContext context) {
    final Color color = AppColors.forStatus(status);

    return SizedBox(
      width: size,
      height: size * 0.62,
      child: CustomPaint(
        painter: _GaugePainter(value: score / 100, color: color),
        child: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: <Widget>[
              const SizedBox(height: 14),
              Text(
                score.toStringAsFixed(0),
                style: TextStyle(
                  color: color,
                  fontSize: 38,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -1.5,
                  height: 1,
                ),
              ),
              const SizedBox(height: 2),
              Text(
                'HEALTH SCORE',
                style: Theme.of(context).textTheme.labelSmall,
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _GaugePainter extends CustomPainter {
  _GaugePainter({required this.value, required this.color});

  final double value;
  final Color color;

  @override
  void paint(Canvas canvas, Size size) {
    final Offset centre = Offset(size.width / 2, size.height);
    final double radius = size.width / 2 - 10;
    final Rect arcRect = Rect.fromCircle(center: centre, radius: radius);

    final Paint track = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12
      ..strokeCap = StrokeCap.round
      ..color = AppColors.border;

    canvas.drawArc(arcRect, math.pi, math.pi, false, track);

    final Paint fill = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 12
      ..strokeCap = StrokeCap.round
      ..shader = SweepGradient(
        startAngle: math.pi,
        endAngle: 2 * math.pi,
        colors: <Color>[color.withValues(alpha: 0.4), color],
      ).createShader(arcRect);

    canvas.drawArc(
      arcRect,
      math.pi,
      math.pi * value.clamp(0.0, 1.0),
      false,
      fill,
    );
  }

  @override
  bool shouldRepaint(covariant _GaugePainter old) =>
      old.value != value || old.color != color;
}
