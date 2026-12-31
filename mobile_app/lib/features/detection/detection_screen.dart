import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/repositories/repositories.dart';
import 'detection_controller.dart';
import 'widgets/detection_result_card.dart';

/// Step 1 of the flow: take a picture, get a yes or a no.
class DetectionScreen extends StatelessWidget {
  const DetectionScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<DetectionController>(
      create: (_) => DetectionController(Services.instance.detection),
      child: const _DetectionView(),
    );
  }
}

class _DetectionView extends StatelessWidget {
  const _DetectionView();

  @override
  Widget build(BuildContext context) {
    final DetectionController controller =
        context.watch<DetectionController>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Detect chicken'),
        actions: <Widget>[
          if (controller.result != null)
            IconButton(
              tooltip: 'Start over',
              onPressed: controller.reset,
              icon: const Icon(Icons.refresh_rounded),
            ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: <Widget>[
            _Preview(controller: controller),
            const SizedBox(height: 18),
            if (controller.error != null) ...<Widget>[
              _ErrorBox(message: controller.error!),
              const SizedBox(height: 16),
            ],
            if (controller.result != null) ...<Widget>[
              DetectionResultCard(result: controller.result!),
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: controller.toggleAnnotated,
                icon: Icon(
                  controller.showAnnotated
                      ? Icons.photo_outlined
                      : Icons.crop_free_rounded,
                  size: 18,
                ),
                label: Text(
                  controller.showAnnotated
                      ? 'Show original photo'
                      : 'Show detection boxes',
                ),
              ),
              const SizedBox(height: 20),
            ],
            Row(
              children: <Widget>[
                Expanded(
                  child: GradientButton(
                    label: 'Camera',
                    icon: Icons.photo_camera_rounded,
                    busy: controller.isBusy,
                    onPressed: controller.isBusy
                        ? null
                        : controller.captureFromCamera,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed:
                        controller.isBusy ? null : controller.pickFromGallery,
                    icon: const Icon(Icons.image_outlined, size: 18),
                    label: const Text('Gallery'),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 14),
            Text(
              'Point the camera at the flock and take one picture. '
              'Khor Guard answers whether there is a chicken in frame and '
              'how many it can count.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

class _Preview extends StatelessWidget {
  const _Preview({required this.controller});

  final DetectionController controller;

  @override
  Widget build(BuildContext context) {
    return AspectRatio(
      aspectRatio: 4 / 3,
      child: Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
          color: AppColors.surface,
          borderRadius: BorderRadius.circular(AppTheme.radius),
          border: Border.all(color: AppColors.border),
        ),
        child: Stack(
          fit: StackFit.expand,
          children: <Widget>[
            if (controller.showAnnotated && controller.annotated != null)
              Image.memory(controller.annotated!, fit: BoxFit.cover)
            else if (controller.image != null)
              Image.file(controller.image!, fit: BoxFit.cover)
            else
              const _EmptyPreview(),
            if (controller.stage == DetectionStage.analysing)
              ColoredBox(
                color: AppColors.background.withValues(alpha: 0.75),
                child: const Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: <Widget>[
                      ShieldMark(size: 76, spinning: true),
                      SizedBox(height: 14),
                      Text(
                        'Looking for chickens...',
                        style: TextStyle(
                          color: AppColors.textSecondary,
                          fontSize: 13,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _EmptyPreview extends StatelessWidget {
  const _EmptyPreview();

  @override
  Widget build(BuildContext context) {
    return const Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          ShieldMark(size: 68),
          SizedBox(height: 14),
          Text(
            'No photo yet',
            style: TextStyle(color: AppColors.textSecondary, fontSize: 13),
          ),
        ],
      ),
    );
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(
        color: AppColors.sick.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(AppTheme.radiusSmall),
        border: Border.all(color: AppColors.sick.withValues(alpha: 0.4)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          const Icon(Icons.error_outline_rounded,
              color: AppColors.sick, size: 18),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              message,
              style: const TextStyle(
                color: AppColors.sick,
                fontSize: 12.5,
                height: 1.4,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
