import 'dart:convert';
import 'package:hourglass/models/notification_model.dart';
import '../services/api_service.dart';
import '../services/auth_service.dart';


class NotificationService {

  Future<List<NotificationModel>?> notificationList() async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot fetch notification list: User is not authenticated.');
      return null;
    }

    try {
      final list = await ApiService.get(
        '/notifications/',
        token: authToken
      );

      // print('NOTIF STATUS: ${list.statusCode}');
      // print('NOTIF BODY: ${list.body}');

      if (list.statusCode == 200 || list.statusCode == 201) {
        final List<dynamic> notificationList = jsonDecode(list.body);
        return notificationList.map((json) => NotificationModel.fromJson(json)).toList();
      } else {
        print('Error fetching notification list: ${list.body} ${list.statusCode}');
        return [];
      }


    } catch (e) {
      print('An error occurred while fetching the list: $e');
      return null;
    }
  }


  Future<int?> getUnreadCount() async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot fetch unread count: User is not authenticated.');
      return null;
    }

    try {
      final unreadCount = await ApiService.get(
        '/notifications/unread-count/',
        token: authToken
      );

      if(unreadCount.statusCode == 200) {
        final Map<String, dynamic> data = jsonDecode(unreadCount.body);
        return data['unread_count'] ?? 0;
      } else {
        print('Error fetching unread count: ${unreadCount.body} ${unreadCount.statusCode}');
        return 0;
      }

    } catch (e) {
      print('An error occurred while fetching unread count: $e');
      return null;
    }
  }

  Future<bool> markAsRead(int notificationId) async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot mark as read: User is not authenticated.');
      return false;
    }

    try {

      final response = await ApiService.patch(
        '/notifications/$notificationId/read/',
        body: {'is_read': true},
        token: authToken
      );

      if (response.statusCode == 200) {
        return true;
      } else {
        print('markAsRead failed (${response.statusCode}): ${response.body}');
        throw Exception('Failed to mark as read (${response.statusCode})');
      }

    } catch (e) {
      print('An error occurred while marking as read: $e');
      return false;
    }
  }


  Future<bool> markAllAsRead() async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot marking all as read: User is not authenticated.');
      return false;
    }

    try {

      final response = await ApiService.post(
        '/notifications/mark-all-read/',
        body: {},
        token: authToken
      );

      if (response.statusCode == 200) {
        return true;
      } else {
        print('markAsRead failed (${response.statusCode}): ${response.body}');
        throw Exception('Failed to mark as read (${response.statusCode})');
      }

    } catch (e) {
      print('An error occurred while marking all as read: $e');
      return false;
    }

  }

  Future<Map<String, dynamic>?> getPreferences() async {

    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot fetch notification preferences: User is not authenticated.');
      return null;
    }

    try {

      final response = await ApiService.get(
        '/notifications/preferences/',
        token: authToken
      );

      if (response.statusCode == 200) {
        final Map<String, dynamic> data = jsonDecode(response.body);
        return data;
      } else {
        print('Notification fetch failed: (${response.statusCode}): ${response.body}');
        return null;
      }

    } catch (e) {
      print('An error occurred while fetching notification preference: $e');
      return null;
    }
  }

  Future<bool> updatePreference(String field, bool value) async {

    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot update notification preferences: User is not authenticated.');
      return false;
    }

    try {

      final response = await ApiService.patch(
        '/notifications/preferences/',
        token: authToken,
        body: {field: value}
      );

      if(response.statusCode == 200) {
        return true;
      } else {
        print('Notification preference update failed: (${response.statusCode}): ${response.body}');
        return false;
      }

    } catch (e) {
      print('An error occurred while updating notification preference: $e');
      return false;
    }

  }

  Future<bool> registerDeviceToken(String fcmToken) async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot register device token: User is not authenticated.');
      return false;
    }

    try {
      final response = await ApiService.post(
        '/devices/register/',
        token: authToken,
        body: {'token' : fcmToken}
      );

      if (response.statusCode == 200 || response.statusCode == 201) {
        return true;
      } else {
        print('Device token register failed: (${response.statusCode}): ${response.body}');
        return false;
      }
    } catch (e) {
      print('An error occurred while registering device token: $e');
      return false;
    }
  }

  Future<bool> unregisterDeviceToken(String fcmToken) async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot unregister device token: User is not authenticated.');
      return false;
    }

    try{
      final response = await ApiService.post(
          '/devices/unregister/',
          token: authToken,
          body: {'token' : fcmToken}
      );

      if (response.statusCode == 200 || response.statusCode == 204) {
        return true;
      } else {
        print('Device token unregister failed: (${response.statusCode}): ${response.body}');
        return false;
      }
    } catch (e) {
      print('An error occurred while unregistering device token: $e');
      return false;
    }
  }


}