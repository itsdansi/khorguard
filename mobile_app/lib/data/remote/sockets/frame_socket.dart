import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:web_socket_channel/web_socket_channel.dart';
import 'package:web_socket_channel/status.dart' as ws_status;

import '../../../core/config/app_config.dart';

/// Connection state, so the UI can show the right thing without guessing.
enum SocketState { idle, connecting, open, closing, closed, error }

/// Shared plumbing for the streaming endpoints.
///
/// Both the segmentation and health sockets follow the same shape: open a
/// connection, send a `start` command, push JPEG frames, read replies, send
/// `stop`. The only difference is how each one reads its replies, which
/// subclasses supply through [handleText] and [handleBinary].
///
/// Frames are throttled to [AppConfig.streamTargetFps] and a new frame is
/// dropped while the previous one is still in flight, so a slow server slows
/// the stream down rather than building an unbounded queue.
abstract class FrameSocket {
  FrameSocket(this.path);

  /// Path under the API prefix, e.g. `/segmentation/stream`.
  final String path;

  WebSocketChannel? _channel;
  StreamSubscription<dynamic>? _subscription;

  final StreamController<SocketState> _stateController =
      StreamController<SocketState>.broadcast();

  Stream<SocketState> get stateStream => _stateController.stream;

  SocketState _state = SocketState.idle;
  SocketState get state => _state;

  String? lastError;

  bool _awaitingReply = false;
  DateTime _lastSentAt = DateTime.fromMillisecondsSinceEpoch(0);

  Duration get _minFrameGap => Duration(
        milliseconds: (1000 / AppConfig.streamTargetFps).round(),
      );

  bool get isOpen => _state == SocketState.open;

  void _setState(SocketState value) {
    _state = value;
    if (!_stateController.isClosed) {
      _stateController.add(value);
    }
  }

  /// Opens the socket and sends the `start` command.
  Future<void> connect({Map<String, dynamic>? startPayload}) async {
    if (_state == SocketState.connecting || _state == SocketState.open) {
      return;
    }

    _setState(SocketState.connecting);
    lastError = null;

    try {
      final Uri uri = Uri.parse(AppConfig.socket(path));
      _channel = WebSocketChannel.connect(uri);

      await _channel!.ready;

      _subscription = _channel!.stream.listen(
        _onMessage,
        onError: (Object error) {
          lastError = error.toString();
          _setState(SocketState.error);
        },
        onDone: () {
          _awaitingReply = false;
          _setState(SocketState.closed);
        },
        cancelOnError: false,
      );

      _setState(SocketState.open);

      send(<String, dynamic>{
        'type': 'start',
        ...?startPayload,
      });
    } catch (error) {
      lastError = error.toString();
      _setState(SocketState.error);
      rethrow;
    }
  }

  void _onMessage(dynamic message) {
    if (message is String) {
      try {
        final Map<String, dynamic> json =
            jsonDecode(message) as Map<String, dynamic>;
        handleText(json);
      } catch (_) {
        // Ignore anything that is not JSON.
      }
      return;
    }

    if (message is List<int>) {
      _awaitingReply = false;
      handleBinary(Uint8List.fromList(message));
    }
  }

  /// Called for every text message. Subclasses decode their own payloads.
  void handleText(Map<String, dynamic> json);

  /// Called for every binary message, normally an annotated JPEG.
  void handleBinary(Uint8List bytes);

  /// Clears the in-flight flag. Sockets that reply with text only (the health
  /// stream) call this from [handleText].
  void markReplyReceived() => _awaitingReply = false;

  void send(Map<String, dynamic> payload) {
    if (_channel == null) {
      return;
    }
    _channel!.sink.add(jsonEncode(payload));
  }

  /// Pushes one JPEG frame, unless the stream is already saturated.
  ///
  /// Returns true when the frame went out.
  bool sendFrame(Uint8List jpeg) {
    if (!isOpen || _channel == null) {
      return false;
    }

    final DateTime now = DateTime.now();

    if (_awaitingReply) {
      return false;
    }

    if (now.difference(_lastSentAt) < _minFrameGap) {
      return false;
    }

    _lastSentAt = now;
    _awaitingReply = true;
    _channel!.sink.add(jpeg);
    return true;
  }

  /// Sends `stop` and waits briefly for the server's closing summary.
  Future<void> disconnect() async {
    if (_channel == null) {
      return;
    }

    _setState(SocketState.closing);

    try {
      send(<String, dynamic>{'type': 'stop'});
      await Future<void>.delayed(const Duration(milliseconds: 400));
      await _channel!.sink.close(ws_status.normalClosure);
    } catch (_) {
      // Closing a socket that is already gone is not an error worth showing.
    }

    await _subscription?.cancel();
    _subscription = null;
    _channel = null;
    _awaitingReply = false;
    _setState(SocketState.closed);
  }

  Future<void> dispose() async {
    await disconnect();
    await _stateController.close();
  }
}
