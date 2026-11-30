import 'dart:convert';
import '../services/api_service.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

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
      final String? refreshToken = await _storage.read(key: 'refresh_token');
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
    }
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

}