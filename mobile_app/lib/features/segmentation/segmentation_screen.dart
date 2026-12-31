import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../core/theme/app_colors.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/brand_widgets.dart';
import '../../data/models/segmentation_frame.dart';
import '../../data/remote/sockets/frame_socket.dart';
import '../../data/repositories/repositories.dart';
import 'segmentation_controller.dart';
import 'widgets/live_stats_bar.dart';

/// Step 2 of the flow: point the camera and watch the masks land live.
class SegmentationScreen extends StatelessWidget {
  const SegmentationScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider<SegmentationController>(
      create: (_) =>
          SegmentationController(Services.instance.segmentation)..prepareCamera(),
      child: const _SegmentationView(),
    );
  }
}

class _SegmentationView extends StatelessWidget {
  const _SegmentationView();

  @override
  Widget build(BuildContext context) {
    final SegmentationController controller =
        context.watch<SegmentationController>();

    return Scaffold(
      appBar: AppBar(
        title: const Text('Live segmentation'),
        actions: <Widget>[
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: Center(child: _ConnectionPill(state: controller.socketState)),
          ),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
          children: <Widget>[
            _Viewport(controller: controller),
            const SizedBox(height: 14),
            LiveStatsBar(
              objects: controller.latest?.detectionCount ?? 0,
              fps: controller.latest?.fps ?? 0,
              inferenceMs: controller.latest?.inferenceMs ?? 0,
              frames: controller.framesReceived,
            ),
            const SizedBox(height: 18),
            if (controller.error != null) ...<Widget>[
              _ErrorBox(message: controller.error!),
              const SizedBox(height: 16),
            ],
            if (controller.isStreaming)
              OutlinedButton.icon(
                onPressed: controller.stop,
                icon: const Icon(Icons.stop_rounded, size: 18),
                label: const Text('Stop stream'),
                style: OutlinedButton.styleFrom(
                  foregroundColor: AppColors.sick,
                  side: BorderSide(
                    color: AppColors.sick.withValues(alpha: 0.5),
                  ),
                ),
              )
            else
              GradientButton(
                label: 'Start live segmentation',
                icon: Icons.sensors_rounded,
                busy: controller.socketState == SocketState.connecting,
                onPressed: controller.start,
              ),
            if (controller.summary != null) ...<Widget>[
              const SizedBox(height: 22),
              const SectionHeader(title: 'Last session'),
              _SummaryCard(controller: controller),
            ],
            const SizedBox(height: 18),
            Text(
              'Frames go to the server over a WebSocket and come back with '
              'masks drawn on. The stream is capped so a slow connection '
              'slows the frame rate rather than queueing up.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}

class _Viewport extends StatelessWidget {
  const _Viewport({required this.controller});

  final SegmentationController controller;

  @override
  Widget build(BuildContext context) {
    final CameraController? camera = controller.camera;

    return AspectRatio(
      aspectRatio: 4 / 3,
      child: Container(
        clipBehavior: Clip.antiAlias,
        decoration: BoxDecoration(
          color: AppColors.surface,
          borderRadius: BorderRadius.circular(AppTheme.radius),
          border: Border.all(
            color: controller.isStreaming
                ? AppColors.brandMint.withValues(alpha: 0.6)
                : AppColors.border,
            width: controller.isStreaming ? 1.6 : 1,
          ),
        ),
        child: Stack(
          fit: StackFit.expand,
          children: <Widget>[
            // Annotated frames take over once they start arriving; before that
            // the raw camera preview keeps the screen alive.
            if (controller.latest?.image != null)
              Image.memory(
                controller.latest!.image!,
                fit: BoxFit.cover,
                gaplessPlayback: true,
              )
            else if (camera != null && camera.value.isInitialized)
              FittedBox(
                fit: BoxFit.cover,
                child: SizedBox(
                  width: camera.value.previewSize?.height ?? 480,
                  height: camera.value.previewSize?.width ?? 640,
                  child: CameraPreview(camera),
                ),
              )
            else
              const Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: <Widget>[
                    ShieldMark(size: 68),
                    SizedBox(height: 14),
                    Text(
                      'Camera not started',
                      style: TextStyle(
                        color: AppColors.textSecondary,
                        fontSize: 13,
                      ),
                    ),
                  ],
                ),
              ),
            if (controller.isStreaming)
              const Positioned(
                top: 12,
                left: 12,
                child: StatusPill(
                  label: 'LIVE',
                  color: AppColors.sick,
                  icon: Icons.fiber_manual_record_rounded,
                  filled: true,
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _ConnectionPill extends StatelessWidget {
  const _ConnectionPill({required this.state});

  final SocketState state;

  @override
  Widget build(BuildContext context) {
    String label = 'Offline';
    Color color = AppColors.textSecondary;

    if (state == SocketState.open) {
      label = 'Connected';
      color = AppColors.healthy;
    } else if (state == SocketState.connecting) {
      label = 'Connecting';
      color = AppColors.atRisk;
    } else if (state == SocketState.closing) {
      label = 'Closing';
      color = AppColors.atRisk;
    } else if (state == SocketState.error) {
      label = 'Error';
      color = AppColors.sick;
    }

    return StatusPill(label: label, color: color);
  }
}

class _SummaryCard extends StatelessWidget {
  const _SummaryCard({required this.controller});

  final SegmentationController controller;

  @override
  Widget build(BuildContext context) {
    final SegmentationSummary summary = controller.summary!;

    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 10,
      crossAxisSpacing: 10,
      childAspectRatio: 2.1,
      children: <Widget>[
        StatTile(label: 'Frames', value: '${summary.totalFrames}'),
        StatTile(
          label: 'Detections',
          value: '${summary.totalDetections}',
          accent: AppColors.brandCyan,
        ),
        StatTile(
          label: 'Avg per frame',
          value: summary.avgObjectsPerFrame.toStringAsFixed(1),
        ),
        StatTile(
          label: 'Peak',
          value: '${summary.peakObjects}',
          accent: AppColors.brandMint,
        ),
      ],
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
