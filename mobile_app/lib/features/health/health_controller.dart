import 'dart:async';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/config/app_config.dart';
import '../../core/utils/frame_grabber.dart';
import '../../data/models/health_record.dart';
import '../../data/remote/api_client.dart';
import '../../data/remote/sockets/frame_socket.dart';
import '../../data/remote/sockets/health_socket.dart';
import '../../data/repositories/repositories.dart';

/// Drives the flock health screen.
///
/// Two modes share one controller: a single picture through the REST endpoint,
/// and a continuous assessment over the WebSocket. Both go through the same
/// repository, so both land in the local database the same way.
class HealthController extends ChangeNotifier {
  HealthController(this._repository);

  final HealthRepository _repository;
  final ImagePicker _picker = ImagePicker();
  final HealthSocket _socket = HealthSocket();
  late final FrameGrabber _grabber = FrameGrabber(onFrame: _socket.sendFrame);

  StreamSubscription<HealthRecord>? _assessmentSub;
  StreamSubscription<SocketState>? _stateSub;

  HealthModelStatus? modelStatus;
  HealthRecord? latest;
  List<HealthRecord> history = <HealthRecord>[];

  SocketState socketState = SocketState.idle;
  File? image;
  String? error;
  bool busy = false;

  bool get isStreaming => socketState == SocketState.open;

  bool get isPlaceholder => modelStatus?.isPlaceholder ?? true;

  Future<void> load() async {
    busy = true;
    notifyListeners();

    try {
      modelStatus = await _repository.modelStatus();
    } on ApiException catch (e) {
      error = e.message;
    }

    history = await _repository.history(flockId: AppConfig.activeFlockId);

    if (history.isNotEmpty) {
      latest ??= history.first;
    }

    busy = false;
    notifyListeners();
  }

  // ---- Single picture ----------------------------------------------------

  Future<void> assessPhoto({bool fromGallery = false}) async {
    busy = true;
    error = null;
    notifyListeners();

    try {
      final XFile? shot = await _picker.pickImage(
        source: fromGallery ? ImageSource.gallery : ImageSource.camera,
        maxWidth: 1600,
        imageQuality: 88,
      );

      if (shot == null) {
        busy = false;
        notifyListeners();
        return;
      }

      image = File(shot.path);

      latest = await _repository.analyze(
        image!,
        flockId: AppConfig.activeFlockId,
        source: fromGallery ? 'gallery' : 'camera',
      );

      history = await _repository.history(flockId: AppConfig.activeFlockId);
    } on ApiException catch (e) {
      error = e.message;
    } catch (e) {
      error = e.toString();
    }

    busy = false;
    notifyListeners();
  }

  // ---- Live stream -------------------------------------------------------

  Future<void> startStream() async {
    error = null;

    if (_grabber.controller == null) {
      try {
        await _grabber.initialise();
      } catch (e) {
        error = e.toString();
        notifyListeners();
        return;
      }
    }

    _stateSub ??= _socket.stateStream.listen((SocketState state) {
      socketState = state;
      if (state == SocketState.error) {
        error = _socket.lastError;
        _grabber.stop();
      }
      notifyListeners();
    });

    _assessmentSub ??= _socket.assessments.listen((HealthRecord record) {
      latest = record;
      notifyListeners();
    });

    try {
      await _socket.connect(
        startPayload: <String, dynamic>{
          if (AppConfig.activeFlockId != null)
            'flock_id': AppConfig.activeFlockId,
          'save_every': 30,
        },
      );
      _grabber.start();
    } catch (e) {
      error = e.toString();
      notifyListeners();
    }
  }

  Future<void> stopStream() async {
    _grabber.stop();
    await _socket.disconnect();
    history = await _repository.history(flockId: AppConfig.activeFlockId);
    notifyListeners();
  }

  @override
  void dispose() {
    _assessmentSub?.cancel();
    _stateSub?.cancel();
    _grabber.dispose();
    _socket.dispose();
    super.dispose();
  }
}
