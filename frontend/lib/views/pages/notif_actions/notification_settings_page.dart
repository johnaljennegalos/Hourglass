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
  bool isLoading = true;

  @override
  void initState(){
    super.initState();
    _loadPreference();
    _updatePreference();
  }

  Future<void> _loadPreference() async {
    final localToken = AuthService.accessToken;

    if (localToken == null) {
      setState(() {
        isLoading = false;
        return;
      });
    }

    final data = await NotificationService().getPreferences();

    if (!mounted) return;

    if (data != null) {
      setState(() {
        inAppEnabled = data['in_app_enabled'] ?? false;
        emailEnabled = data['email_enabled'] ?? false;
      });
    }

    isLoading = false;

  }

  Future<void> _updatePreference(String field, bool value) async {
    final localToken = AuthService.accessToken;

    if (localToken == null) {
      setState(() {
        isLoading = false;
        return;
      });
    }

    final success = await NotificationService().updatePreference(field, value);

    if (!mounted) return;

    if (!success) {
      setState(() {
        inAppEnabled = !value;
        emailEnabled = !value;

        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('An error occurred: $e'),
            backgroundColor: Colors.red,
          ),
        );
      });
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
        children: [
          SwitchListTile(
            title: Text('In-App Notifications'),
            subtitle: Text('Alerts inside the app'),
            value: inAppNotif,
            onChanged: onChanged,
          ),
          Divider(),
          SwitchListTile(
            title: Text('Email Notifications'),
            subtitle: Text('Booking updates via email'),
            value: emailNotif,
            onChanged: onChanged,
          ),
        ],
      ),
    );
  }
}

//inapp
//email
//push
