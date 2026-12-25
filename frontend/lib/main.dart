import 'package:flutter/material.dart';
import 'package:hourglass/services/auth_service.dart';
import 'package:hourglass/views/pages/instructor/instructor_dashboard.dart';
import 'package:hourglass/views/pages/student/student_dashboard.dart';
import 'package:hourglass/views/pages/welcome_page.dart';
import 'package:google_sign_in/google_sign_in.dart';
import 'package:hourglass/core/constants/auth_constants.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:hourglass/firebase_options.dart';
import 'package:hourglass/services/push_notification_service.dart';


Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  await GoogleSignIn.instance.initialize(
      serverClientId: AuthConstants.googleWebClientId,
  );

  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);

  final isLoggedIn = await AuthService.tryAutoLogin();
  Widget initialScreen = const WelcomePage();

  if (isLoggedIn) {
    await PushNotificationService.instance.init();
    final role = await AuthService.getSavedRole();

    if (role == 'ST') {
      initialScreen = StudentDashboard();
    } else if (role == 'IN') {
      initialScreen = InstructorDashboard();
    } else {
      initialScreen = WelcomePage();
    }
  }


  runApp(MyApp(initialScreen: initialScreen));
}

class MyApp extends StatelessWidget {
  final Widget initialScreen;
  const MyApp({super.key, this.initialScreen = const WelcomePage()});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      home: initialScreen,
    );
  }
}