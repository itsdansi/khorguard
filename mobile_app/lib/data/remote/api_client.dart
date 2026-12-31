import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../../core/config/app_config.dart';

/// Thrown for anything the UI should show as a failure.
class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

/// Thin wrapper over `http` that every feature API shares.
///
/// It owns the base URL, the timeout, JSON decoding and error shaping, so the
/// feature clients below stay short.
class ApiClient {
  ApiClient({http.Client? client}) : _client = client ?? http.Client();

  final http.Client _client;

  Uri _uri(String path, [Map<String, dynamic>? query]) {
    final Uri base = Uri.parse(AppConfig.api(path));

    if (query == null || query.isEmpty) {
      return base;
    }

    return base.replace(
      queryParameters: query.map(
        (String k, dynamic v) => MapEntry<String, String>(k, '$v'),
      ),
    );
  }

  Future<dynamic> getJson(String path, {Map<String, dynamic>? query}) async {
    return _guard(() async {
      final http.Response response =
          await _client.get(_uri(path, query)).timeout(AppConfig.requestTimeout);
      return _decode(response);
    });
  }

  /// Posts one file plus optional form fields as `multipart/form-data`.
  Future<dynamic> postFile(
    String path, {
    required File file,
    String field = 'image',
    Map<String, String> fields = const <String, String>{},
    String? contentType,
  }) async {
    return _guard(() async {
      final http.MultipartRequest request =
          http.MultipartRequest('POST', _uri(path))
            ..fields.addAll(fields)
            ..files.add(await http.MultipartFile.fromPath(field, file.path));

      final http.StreamedResponse streamed =
          await request.send().timeout(AppConfig.requestTimeout);
      final http.Response response = await http.Response.fromStream(streamed);

      return _decode(response);
    });
  }

  /// Posts a file and returns the raw bytes, for endpoints that reply with an
  /// image or a zip rather than JSON.
  Future<List<int>> postFileForBytes(
    String path, {
    required File file,
    String field = 'image',
    Map<String, String> fields = const <String, String>{},
  }) async {
    return _guard(() async {
      final http.MultipartRequest request =
          http.MultipartRequest('POST', _uri(path))
            ..fields.addAll(fields)
            ..files.add(await http.MultipartFile.fromPath(field, file.path));

      final http.StreamedResponse streamed =
          await request.send().timeout(AppConfig.requestTimeout);

      if (streamed.statusCode >= 400) {
        throw ApiException(
          'Request failed (${streamed.statusCode}).',
          statusCode: streamed.statusCode,
        );
      }

      return streamed.stream.toBytes();
    });
  }

  dynamic _decode(http.Response response) {
    if (response.statusCode >= 400) {
      String message = 'Request failed (${response.statusCode}).';

      try {
        final dynamic body = jsonDecode(response.body);
        if (body is Map && body['detail'] != null) {
          message = body['detail'].toString();
        }
      } catch (_) {
        // Keep the generic message.
      }

      throw ApiException(message, statusCode: response.statusCode);
    }

    if (response.body.isEmpty) {
      return null;
    }

    return jsonDecode(utf8.decode(response.bodyBytes));
  }

  Future<T> _guard<T>(Future<T> Function() action) async {
    try {
      return await action();
    } on SocketException {
      throw ApiException(
        'Cannot reach the server at ${AppConfig.baseUrl}. '
        'Check the address in Settings and that the API is running.',
      );
    } on HttpException catch (e) {
      throw ApiException(e.message);
    } on FormatException {
      throw ApiException('The server sent a response the app could not read.');
    }
  }

  void close() => _client.close();
}
