/// Every path the app calls, in one place.
///
/// Mirrors the FastAPI routers under `app/`. Keep this in step with
/// `docs/03_api_contract.md`.
class ApiEndpoints {
  ApiEndpoints._();

  // Liveness.
  static const String health = '/health/';

  // Detection - still images.
  static const String detectAnalyze = '/detection/analyze';
  static const String detectAnnotated = '/detection/image';
  static const String detectionRecords = '/detection/records';
  static const String detectionSocket = '/detection/video';

  // Segmentation - video.
  static const String segmentVideo = '/segmentation/video';
  static const String segmentationSessions = '/segmentation/sessions';
  static const String segmentationSocket = '/segmentation/stream';

  // Flock health.
  static const String healthStatus = '/health-analysis/status';
  static const String healthImage = '/health-analysis/image';
  static const String healthRecords = '/health-analysis/records';
  static const String healthSocket = '/health-analysis/stream';

  // Farm reference data.
  static const String farms = '/farm/farms';
  static const String flocks = '/farm/flocks';
  static const String alerts = '/farm/alerts';
}
