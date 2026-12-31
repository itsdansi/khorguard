import 'package:shared_preferences/shared_preferences.dart';

/// Where the API lives and how the streams behave.
///
/// The defaults assume the backend runs on the development machine. On a real
/// Android device, `localhost` is the phone itself, so the host must be the
/// machine's LAN address - the Settings screen edits it at runtime.
class AppConfig {
  AppConfig._();

  static const String _hostKey = 'api_base_url';
  static const String _flockKey = 'active_flock_id';

  /// Android emulator reaches the host machine on 10.0.2.2.
  /// iOS simulator and desktop can use 127.0.0.1.
  static const String defaultBaseUrl = 'http://10.0.2.2:8000';

  static const String apiPrefix = '/api/v1';

  static String _baseUrl = defaultBaseUrl;
  static String? _activeFlockId;

  static String get baseUrl => _baseUrl;
  static String? get activeFlockId => _activeFlockId;

  /// Base URL with the `http` scheme swapped for `ws`.
  static String get socketBaseUrl =>
      _baseUrl.replaceFirst(RegExp(r'^http'), 'ws');

  static String api(String path) => '$_baseUrl$apiPrefix$path';

  static String socket(String path) => '$socketBaseUrl$apiPrefix$path';

  static Future<void> load() async {
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    _baseUrl = prefs.getString(_hostKey) ?? defaultBaseUrl;
    _activeFlockId = prefs.getString(_flockKey);
  }

  static Future<void> setBaseUrl(String value) async {
    final String cleaned = value.trim().replaceAll(RegExp(r'/+$'), '');
    _baseUrl = cleaned.isEmpty ? defaultBaseUrl : cleaned;
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    await prefs.setString(_hostKey, _baseUrl);
  }

  static Future<void> setActiveFlockId(String? value) async {
    _activeFlockId = value;
    final SharedPreferences prefs = await SharedPreferences.getInstance();
    if (value == null) {
      await prefs.remove(_flockKey);
    } else {
      await prefs.setString(_flockKey, value);
    }
  }

  // Streaming behaviour.
  static const int streamTargetFps = 8;
  static const int streamJpegQuality = 70;
  static const Duration requestTimeout = Duration(seconds: 30);
}
