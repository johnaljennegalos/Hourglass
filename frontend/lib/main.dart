import 'package:flutter/material.dart';
import 'package:hourglass/views/pages/welcome_page.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:hourglass/core/constants/auth_constants.dart';


Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await GoogleSignIn.instance.initialize(
      serverClientId: AuthConstants.googleWebClientId,
  );

  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      home: const WelcomePage(),
    );
  }
}