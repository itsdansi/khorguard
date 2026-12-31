import 'dart:async';
import 'dart:typed_data';

import 'package:camera/camera.dart';
import 'package:flutter/foundation.dart';

import '../../core/config/app_config.dart';
import '../../core/utils/frame_grabber.dart';
import '../../data/models/segmentation_frame.dart';
import '../../data/remote/sockets/frame_socket.dart';
import '../../data/remote/sockets/segmentation_socket.dart';
import '../../data/repositories/repositories.dart';

/// Drives the live segmentation screen.
///
/// Camera -> JPEG frame -> WebSocket -> annotated frame back -> screen.
/// The socket throttles and drops frames on its own, so this class only has to
/// care about the lifecycle and the running statistics.
class SegmentationController extends ChangeNotifier {
  SegmentationController(this._repository);

  final SegmentationRepository _repository;
  final SegmentationSocket _socket = SegmentationSocket();
  late final FrameGrabber _grabber = FrameGrabber(onFrame: _socket.sendFrame);

  StreamSubscription<SegmentationFrame>? _frameSub;
  StreamSubscription<SegmentationSummary>? _summarySub;
  StreamSubscription<SocketState>? _stateSub;

  SocketState socketState = SocketState.idle;
  SegmentationFrame? latest;
  SegmentationSummary? summary;
  String? error;
  bool cameraReady = false;

  DateTime? _startedAt;

  // Running statistics for the live bar.
  int framesReceived = 0;
  int peakObjects = 0;
  double _objectSum = 0;

  double get avgObjects =>
      framesReceived == 0 ? 0 : _objectSum / framesReceived;

  bool get isStreaming => socketState == SocketState.open;

  CameraController? get camera => _grabber.controller;

  Future<void> prepareCamera() async {
    try {
      await _grabber.initialise();
      cameraReady = true;
      error = null;
    } on CameraException catch (e) {
      error = e.description ?? 'Could not open the camera.';
      cameraReady = false;
    } catch (e) {
      error = e.toString();
      cameraReady = false;
    }

    notifyListeners();
  }

  Future<void> start() async {
    if (!cameraReady) {
      await prepareCamera();
      if (!cameraReady) {
        return;
      }
    }

    error = null;
    summary = null;
    framesReceived = 0;
    peakObjects = 0;
    _objectSum = 0;
    _startedAt = DateTime.now();

    _stateSub ??= _socket.stateStream.listen((SocketState state) {
      socketState = state;
      if (state == SocketState.error) {
        error = _socket.lastError;
        _grabber.stop();
      }
      notifyListeners();
    });

    _frameSub ??= _socket.frames.listen(_onFrame);
    _summarySub ??= _socket.summaries.listen(_onSummary);

    try {
      await _socket.connect(
        startPayload: <String, dynamic>{
          if (AppConfig.activeFlockId != null)
            'flock_id': AppConfig.activeFlockId,
        },
      );
      _grabber.start();
    } catch (e) {
      error = e.toString();
      notifyListeners();
    }
  }

  void _onFrame(SegmentationFrame frame) {
    latest = frame;
    framesReceived += 1;
    _objectSum += frame.detectionCount;
    if (frame.detectionCount > peakObjects) {
      peakObjects = frame.detectionCount;
    }
    notifyListeners();
  }

  Future<void> _onSummary(SegmentationSummary value) async {
    summary = value;
    await _repository.saveSession(
      value,
      flockId: AppConfig.activeFlockId,
      startedAt: _startedAt,
    );
    notifyListeners();
  }

  Future<void> stop() async {
    _grabber.stop();
    await _socket.disconnect();
    notifyListeners();
  }

  @override
  void dispose() {
    _frameSub?.cancel();
    _summarySub?.cancel();
    _stateSub?.cancel();
    _grabber.dispose();
    _socket.dispose();
    super.dispose();
  }
}
