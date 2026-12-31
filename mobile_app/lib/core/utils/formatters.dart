import 'package:intl/intl.dart';

class Fmt {
  Fmt._();

  static final DateFormat _time = DateFormat('HH:mm');
  static final DateFormat _dayTime = DateFormat('d MMM, HH:mm');

  static String time(DateTime? value) => value == null ? '' : _time.format(value);

  static String dayTime(DateTime? value) =>
      value == null ? '' : _dayTime.format(value);

  /// "just now", "14m ago", "3h ago", "2d ago"
  static String ago(DateTime? value) {
    if (value == null) {
      return '';
    }

    final Duration diff = DateTime.now().difference(value);

    if (diff.inMinutes < 1) {
      return 'just now';
    }
    if (diff.inMinutes < 60) {
      return '${diff.inMinutes}m ago';
    }
    if (diff.inHours < 24) {
      return '${diff.inHours}h ago';
    }
    if (diff.inDays < 7) {
      return '${diff.inDays}d ago';
    }

    return _dayTime.format(value);
  }

  static String percent(double value, {int decimals = 0}) =>
      '${value.toStringAsFixed(decimals)}%';

  static String confidence(double value) =>
      '${(value * 100).toStringAsFixed(0)}%';

  static String ms(double value) => '${value.toStringAsFixed(0)} ms';
}
