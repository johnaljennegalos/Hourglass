import 'package:flutter/material.dart';
import 'dart:convert';
import 'package:hourglass/services/auth_service.dart';
import 'package:hourglass/services/api_service.dart';

class NotificationSettingsPage extends StatefulWidget {
  const NotificationSettingsPage({super.key});

  @override
  State<NotificationSettingsPage> createState() => _NotificationSettingsPageState();
}

class _NotificationSettingsPageState extends State<NotificationSettingsPage> {
  bool inAppNotif = true;
  bool emailNotif = false;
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
    }

    final response = ApiService.get(endpoint)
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
