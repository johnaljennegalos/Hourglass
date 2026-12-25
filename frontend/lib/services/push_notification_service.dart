import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:hourglass/services/notification_service.dart';
import 'dart:async';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

class PushNotificationService {
  PushNotificationService._();
  static final PushNotificationService instance = PushNotificationService._();

  final _firebaseMessaging = FirebaseMessaging.instance;
  final _notificationService = NotificationService();
  final FlutterLocalNotificationsPlugin _localNotifications = FlutterLocalNotificationsPlugin();
  StreamSubscription<String>? _tokenRefreshSubscription;
  StreamSubscription<RemoteMessage>? _remoteMessageNotif;

  static const AndroidNotificationChannel _channel = AndroidNotificationChannel(
    'high_importance_channel',
    'High Importance Notifications',
    description: 'Used for important Hourglass notifications.',
    importance: Importance.high
  );

  Future<void> _initLocalNotifications() async {
    const androidSettings = AndroidInitializationSettings('@mipmap/ic_launcher');
    const initializationSettings = InitializationSettings(android: androidSettings);

    await _localNotifications.initialize(settings: initializationSettings);

    await _localNotifications.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()?.createNotificationChannel(_channel);

  }

  Future<void> init() async{
    print('[FCM] init() started');
    final settings = await _firebaseMessaging.requestPermission(alert: true, badge: true, sound: true);
    print('[FCM] permission status: ${settings.authorizationStatus}');

    if (settings.authorizationStatus == AuthorizationStatus.denied){
      print('Push notification permission denied.');
      return;
    }

    await _initLocalNotifications();

    try{
      final token = await _firebaseMessaging.getToken();
      print('[FCM] FULL TOKEN: $token');
      print('[FCM] token fetched: ${token != null ? "YES (${token.substring(0, 15)}...)" : "NULL"}');
      if (token != null) {
        final ok = await _notificationService.registerDeviceToken(token);
        print('[FCM] registerDeviceToken result: $ok');
      }

      await _tokenRefreshSubscription?.cancel();
      await _remoteMessageNotif?.cancel();
      _remoteMessageNotif = FirebaseMessaging.onMessage.listen((RemoteMessage message) {
        final notification = message.notification;

        if (notification == null) {
          return;
        }

        _localNotifications.show(
          id: notification.hashCode,
          title: notification.title,
          body: notification.body,
          notificationDetails: NotificationDetails(
            android: AndroidNotificationDetails(
              _channel.id,
              _channel.name,
              channelDescription: _channel.description,
              importance: _channel.importance,
              priority: Priority.high
            ),
          )
        );
      });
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
    await _remoteMessageNotif?.cancel();
    _remoteMessageNotif = null;
    await _localNotifications.cancelAll();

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