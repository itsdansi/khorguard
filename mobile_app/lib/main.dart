import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import 'app.dart';
import 'core/config/app_config.dart';
import 'data/local/seed_data.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await SystemChrome.setPreferredOrientations(
    <DeviceOrientation>[DeviceOrientation.portraitUp],
  );

  // Saved server address and active flock.
  await AppConfig.load();

  // Opens the local database and fills it the first time only, so a fresh
  // install has something to show before it has ever reached the API.
  await SeedData.seedIfEmpty();

  runApp(const KhorGuardApp());
}
