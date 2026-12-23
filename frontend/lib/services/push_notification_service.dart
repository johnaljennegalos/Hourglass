import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:hourglass/services/notification_service.dart';
import 'dart:async';

class PushNotificationService {
  PushNotificationService._();
  static final PushNotificationService instance = PushNotificationService._();

  final _firebaseMessaging = FirebaseMessaging.instance;
  final _notificationService = NotificationService();
  StreamSubscription<String>? _tokenRefreshSubscription;

  Future<void> init() async{
    print('[FCM] init() started');
    final settings = await _firebaseMessaging.requestPermission(alert: true, badge: true, sound: true);
    print('[FCM] permission status: ${settings.authorizationStatus}');

    if (settings.authorizationStatus == AuthorizationStatus.denied){
      print('Push notification permission denied.');
      return;
    }

    try{
      final token = await _firebaseMessaging.getToken();
      print('[FCM] FULL TOKEN: $token');
      print('[FCM] token fetched: ${token != null ? "YES (${token.substring(0, 15)}...)" : "NULL"}');
      if (token != null) {
        final ok = await _notificationService.registerDeviceToken(token);
        print('[FCM] registerDeviceToken result: $ok');
      }

      await _tokenRefreshSubscription?.cancel();
      _tokenRefreshSubscription = _firebaseMessaging.onTokenRefresh.listen((newToken) {
        print('[FCM] token refreshed');
        _notificationService.registerDeviceToken(newToken);
      });
    } catch (e) {
      print('init error: $e');
    }
  }

  Future<bool> cleanupOnLogout() async {

    await _tokenRefreshSubscription?.cancel();
    _tokenRefreshSubscription = null;

    try{
      final token = await _firebaseMessaging.getToken();

      if (token != null) {
        await _notificationService.unregisterDeviceToken(token);
        await _firebaseMessaging.deleteToken();
      }

      return true;
    } catch (e) {
      print('Error cleaning push notifications: $e');
      return false;
    }
  }

}