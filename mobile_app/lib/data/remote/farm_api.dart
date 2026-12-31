import '../../core/config/api_endpoints.dart';
import '../models/alert.dart';
import '../models/flock.dart';
import 'api_client.dart';

/// Reference data: which farms and flocks exist, and what needs attention.
class FarmApi {
  FarmApi(this._client);

  final ApiClient _client;

  Future<List<Flock>> flocks({String? farmId}) async {
    final dynamic json = await _client.getJson(
      ApiEndpoints.flocks,
      query: <String, dynamic>{if (farmId != null) 'farm_id': farmId},
    );

    return (json as List<dynamic>)
        .map((dynamic e) => Flock.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<FarmAlert>> alerts({bool unreadOnly = false}) async {
    final dynamic json = await _client.getJson(
      ApiEndpoints.alerts,
      query: <String, dynamic>{'unread_only': unreadOnly},
    );

    return (json as List<dynamic>)
        .map((dynamic e) => FarmAlert.fromJson(e as Map<String, dynamic>))
        .toList();
  }
}
