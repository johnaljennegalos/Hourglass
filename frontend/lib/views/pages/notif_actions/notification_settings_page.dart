import 'package:flutter/material.dart';
import 'dart:convert';
import 'package:hourglass/services/auth_service.dart';
import 'package:hourglass/services/api_service.dart';
import 'package:hourglass/services/notification_service.dart';

class NotificationSettingsPage extends StatefulWidget {
  const NotificationSettingsPage({super.key});

  @override
  State<NotificationSettingsPage> createState() => _NotificationSettingsPageState();
}

class _NotificationSettingsPageState extends State<NotificationSettingsPage> {
  bool inAppEnabled = true;
  bool emailEnabled = false;
  bool pushEnabled = true;
  bool isLoading = true;

  @override
  void initState(){
    super.initState();
    _loadPreference();
  }

  Future<void> _loadPreference() async {
    final localToken = AuthService.accessToken;

    if (localToken == null) {
      setState(() {
        isLoading = false;
      });

      return;
    }

    final data = await NotificationService().getPreferences();

    if (!mounted) return;

    if (data != null) {
      setState(() {
        inAppEnabled = data['in_app_enabled'] ?? true;
        emailEnabled = data['email_enabled'] ?? false;
        pushEnabled = data['push_enabled'] ?? true;
      });
    }

    setState(() {
      isLoading = false;
    });

  }

  Future<void> _updatePreference(String field, bool value) async {
    final localToken = AuthService.accessToken;

    if (localToken == null) {
      setState(() {
        isLoading = false;
      });

      return;
    }

    setState(() {
      if (field == 'in_app_enabled'){
        inAppEnabled = value;
      } else if (field == 'email_enabled') {
        emailEnabled = value;
      } else if (field == 'push_enabled') {
        pushEnabled = value;
      }
    });

    final success = await NotificationService().updatePreference(field, value);


    if (!mounted) return;

    if (!success) {
      setState(() {
        if (field == 'in_app_enabled'){
          inAppEnabled = !value;
        } else if (field == 'email_enabled') {
          emailEnabled = !value;
        } else if (field == 'push_enabled') {
          pushEnabled = !value;
        }
      });

      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Failed to update notification preference. Please try again.'),
          backgroundColor: Colors.red,
        ),
      );
    }

  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Notification Settings'),
      ),
      body: isLoading ? Center(
        child: CircularProgressIndicator(),
      ) : ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: SwitchListTile(
              title: Text('In-App Notifications'),
              subtitle: Text('Alerts inside the app'),
              value: inAppEnabled,
              onChanged: (bool newValue) {
                _updatePreference('in_app_enabled', newValue);
              },
            ),
          ),
          Card(
            child: SwitchListTile(
              title: Text('Email Notifications'),
              subtitle: Text('Booking updates via email'),
              value: emailEnabled,
              onChanged: (bool newValue) {
                _updatePreference('email_enabled', newValue);
              },
            ),
          ),
          Card(
            child: SwitchListTile(
              title: Text('Push Notifications'),
              subtitle: Text('Booking updates on your device'),
              value: pushEnabled,
              onChanged: (bool newValue) {
                _updatePreference('push_enabled', newValue);
              },
            ),
          ),
        ],
      ),
    );
  }
}

//inapp
//email
//push
