import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:camera/camera.dart';

import '../config/app_config.dart';

/// Pulls JPEG frames off the camera at a steady rate for the streaming screens.
///
/// It uses `takePicture()` on a timer rather than `startImageStream`. The image
/// stream hands back YUV420 on Android and BGRA on iOS, and converting either
/// to JPEG in Dart costs more than it saves at these frame rates - it also
/// differs per platform, which is a lot of surface for bugs. `takePicture` at
/// a low resolution preset gives a real JPEG on both platforms with no
/// conversion, at roughly 5-8 fps, which is what the server can process anyway.
///
/// If the pipeline ever needs 20+ fps, the upgrade is a native plugin doing
/// the YUV conversion; swapping it in means changing this class only.
class FrameGrabber {
  FrameGrabber({required this.onFrame, this.fps = AppConfig.streamTargetFps});

  /// Called for every captured frame. Return true if it was sent, so the
  /// grabber can keep its own rate honest.
  final bool Function(Uint8List jpeg) onFrame;

  final int fps;

  CameraController? _controller;
  Timer? _timer;
  bool _busy = false;

  CameraController? get controller => _controller;
  bool get isRunning => _timer != null;

  /// Opens the first back-facing camera it finds.
  Future<CameraController> initialise() async {
    final List<CameraDescription> cameras = await availableCameras();

    if (cameras.isEmpty) {
      throw CameraException('no_camera', 'This device has no usable camera.');
    }

    final CameraDescription camera = cameras.firstWhere(
      (CameraDescription c) => c.lensDirection == CameraLensDirection.back,
      orElse: () => cameras.first,
    );

    final CameraController controller = CameraController(
      camera,
      ResolutionPreset.medium,
      enableAudio: false,
      imageFormatGroup: ImageFormatGroup.jpeg,
    );

    await controller.initialize();
    _controller = controller;
    return controller;
  }

  void start() {
    if (_controller == null || !_controller!.value.isInitialized) {
      return;
    }

    _timer?.cancel();
    _timer = Timer.periodic(
      Duration(milliseconds: (1000 / fps).round()),
      (_) => _tick(),
    );
  }

  Future<void> _tick() async {
    if (_busy || _controller == null || !_controller!.value.isInitialized) {
      return;
    }

    _busy = true;

    try {
      final XFile shot = await _controller!.takePicture();
      final Uint8List bytes = await shot.readAsBytes();

      onFrame(bytes);

      // takePicture writes to a temp file; clean up as we go so a long
      // session does not fill the device.
      unawaited(File(shot.path).delete().catchError((_) => File(shot.path)));
    } on CameraException {
      // A dropped frame is not worth interrupting the stream for.
    } finally {
      _busy = false;
    }
  }

  void stop() {
    _timer?.cancel();
    _timer = null;
  }

  Future<void> dispose() async {
    stop();
    await _controller?.dispose();
    _controller = null;
  }
}
