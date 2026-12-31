import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/config/app_config.dart';
import '../../data/models/detection_result.dart';
import '../../data/remote/api_client.dart';
import '../../data/repositories/repositories.dart';

enum DetectionStage { idle, picking, analysing, done, failed }

/// Drives the capture-and-detect screen.
class DetectionController extends ChangeNotifier {
  DetectionController(this._repository);

  final DetectionRepository _repository;
  final ImagePicker _picker = ImagePicker();

  DetectionStage stage = DetectionStage.idle;
  File? image;
  DetectionResult? result;
  Uint8List? annotated;
  String? error;
  bool showAnnotated = false;

  bool get isBusy =>
      stage == DetectionStage.analysing || stage == DetectionStage.picking;

  Future<void> captureFromCamera() => _pick(ImageSource.camera, 'camera');

  Future<void> pickFromGallery() => _pick(ImageSource.gallery, 'gallery');

  Future<void> _pick(ImageSource source, String label) async {
    stage = DetectionStage.picking;
    error = null;
    notifyListeners();

    try {
      final XFile? shot = await _picker.pickImage(
        source: source,
        maxWidth: 1600,
        imageQuality: 88,
      );

      if (shot == null) {
        stage = result == null ? DetectionStage.idle : DetectionStage.done;
        notifyListeners();
        return;
      }

      image = File(shot.path);
      annotated = null;
      showAnnotated = false;
      await analyse(source: label);
    } catch (e) {
      error = e.toString();
      stage = DetectionStage.failed;
      notifyListeners();
    }
  }

  Future<void> analyse({String source = 'camera'}) async {
    final File? file = image;

    if (file == null) {
      return;
    }

    stage = DetectionStage.analysing;
    error = null;
    notifyListeners();

    try {
      result = await _repository.analyze(
        file,
        flockId: AppConfig.activeFlockId,
        source: source,
      );
      stage = DetectionStage.done;
    } on ApiException catch (e) {
      error = e.message;
      stage = DetectionStage.failed;
    } catch (e) {
      error = e.toString();
      stage = DetectionStage.failed;
    }

    notifyListeners();
  }

  /// Fetches the drawn version lazily, only when the user asks to see it.
  Future<void> toggleAnnotated() async {
    if (image == null) {
      return;
    }

    if (annotated != null) {
      showAnnotated = !showAnnotated;
      notifyListeners();
      return;
    }

    try {
      annotated = await _repository.annotated(image!);
      showAnnotated = true;
    } on ApiException catch (e) {
      error = e.message;
    }

    notifyListeners();
  }

  void reset() {
    stage = DetectionStage.idle;
    image = null;
    result = null;
    annotated = null;
    showAnnotated = false;
    error = null;
    notifyListeners();
  }
}
