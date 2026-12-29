import 'dart:convert';
import 'package:google_sign_in/google_sign_in.dart';

import '../services/api_service.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:hourglass/services/push_notification_service.dart';

class AuthService {
  static String? _accessToken;

  static String? get accessToken => _accessToken;
  static const _storage = FlutterSecureStorage();

  static Future<String?> signInUser(String username, String password) async {
    try{
      final response = await ApiService.post(
        '/auth/sign_in/',
        body: {
          'username' : username,
          'password' : password
        },
      );

      if (response.statusCode == 200){
        final Map<String, dynamic> responseData = jsonDecode(response.body);

        await _storage.write(key: 'jwt_access', value: responseData['access']);
        await _storage.write(key: 'jwt_refresh', value: responseData['refresh']);
        await _storage.write(key: 'role', value: responseData['role']);

        _accessToken = responseData['access'];
        await PushNotificationService.instance.init();

        // print('Token successfully extracted: $_accessToken');
        return responseData['role'] as String?;

      } else {
        final Map<String, dynamic> errorData = jsonDecode(response.body);
        print('Sign In failed [${response.statusCode}]: ${errorData['detail'] ?? response.body}');
        return null;
      }
    } catch (e) {
      print('An error occurred: $e');
      return null;
    }
  }

  static Future<bool> tryAutoLogin() async {

    try{
      final storedToken = await _storage.read(key: 'jwt_access');
      if (storedToken != null){
        _accessToken = storedToken;
        return true;
      } else {
        _accessToken = null;
        return false;
      }
    } catch (e) {
      print(e);
      return false;
    }

  }

  static Future<void> logout() async {
    try{
      await PushNotificationService.instance.cleanupOnLogout();

      final String? refreshToken = await _storage.read(key: 'jwt_refresh');
      if(refreshToken != null && _accessToken != null) {
        await ApiService.post(
          '/auth/logout/',
          body: {'refresh_token': refreshToken},
          token: _accessToken,
        );
        print('Token successfully blacklisted on server.');
      }
    } catch (e) {
      print('Backend logout failed or skipped (e.g. offline or expired token): $e');
    } finally {
      await _storage.deleteAll();
      _accessToken = null;
      try {
        await GoogleSignIn.instance.signOut();
      } catch (e) {
        print('Google sign-out failed: $e');
      }
    }
  }

  static Future<String?> getSavedRole() async {
    return await _storage.read(key: 'role');
  }

  static Future<String> requestPasswordReset(String email) async {
    try {

      final response = await ApiService.post(
        '/password-reset/request/',
        body: {'email': email.trim()},
      );

      final data = jsonDecode(response.body) as Map<String, dynamic>;

      if (response.statusCode == 200) {
        return data['detail'] ?? 'Reset code sent.';
      } else {
        throw Exception(data['email']?[0] ?? data['detail'] ?? 'Failed to send reset code.');
      }

    } catch (e) {
      rethrow;
    }
  }


  static Future<String> confirmPasswordReset({required String email, required String code, required String newPassword}) async {
    try {

      final response = await ApiService.post(
        '/password-reset/confirm/',
        body: {
          'email': email.trim(),
          'code': code.trim(),
          'new_password': newPassword
        }
      );

      final data = jsonDecode(response.body) as Map<String, dynamic>;

      if (response.statusCode == 200) {
        return data['detail'] ?? 'Password reset successful.';
      } else {
        throw Exception(data['detail'] ?? data['code']?[0] ?? data['new_password']?[0] ?? data['email']?[0] ?? 'Password reset failed.');
      }

    } catch (e) {
      rethrow;
    }
  }

  static Future<String?> getGoogleIdToken() async {

    try {
      final count = await GoogleSignIn.instance.authenticate();
      final idToken = count.authentication.idToken;

      if(idToken != null) {
        return idToken;
      } else {
        throw Exception();
      }
    } on GoogleSignInException catch (e) {
      if (e.code == GoogleSignInExceptionCode.canceled){
        return null;
      } else {
        rethrow;
      }
    }

  }


  static Future<Map<String, dynamic>> authenticateWithGoogle(String idToken, String? role) async {
    try {

      Map<String, dynamic> data = {
        'id_token': idToken,
        if (role != null) 'role': role,
      };

      final response = await ApiService.post(
        '/auth/google/',
        body: data
      );

      final responseData = jsonDecode(response.body) as Map<String, dynamic>;

      if(response.statusCode == 200) {
        if (responseData['needs_role_selection'] == false){
          await _storage.write(key: 'jwt_access', value: responseData['access']);
          await _storage.write(key: 'jwt_refresh', value: responseData['refresh']);
          await _storage.write(key: 'role', value: responseData['role']);
          await _storage.write(key: 'id', value: responseData['id']?.toString());

          _accessToken = responseData['access'];
          await PushNotificationService.instance.init();
        }
        return responseData;
      } else {
        throw Exception(responseData['detail'] ?? responseData['id_token']?[0] ?? responseData['role']?[0] ?? 'Google authentication failed.');
      }

    } catch (e) {
      rethrow;
    }
  }

  Future<Map<String, dynamic>?> fetchSecurityStatus() async {

    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot fetch profile: User is not authenticated.');
      return null;
    }

    try {
      final response = await ApiService.get(
        '/security/status/',
        token: authToken
      );

      print('${response.statusCode} ${response.body}');

      if (response.statusCode == 200) {
        final responseData = jsonDecode(response.body) as Map<String, dynamic>;
        return responseData;
      } else {
        return null;
      }
    } catch (e) {
      print(e);
      return null;
    }

  }


  Future<bool> logoutAllDevices() async {
    String? authToken = AuthService.accessToken;

    if (authToken == null){
      print('Cannot log out of all devices: User is not authenticated.');
      return false;
    }

    try{
      final response = await ApiService.post(
        '/security/logout-all/',
        token: authToken,
        body: {}
      );

      if(response.statusCode == 200) {
        return true;
      } else {
        return false;
      }
    } catch (e) {
      return false;
    }


  }

}