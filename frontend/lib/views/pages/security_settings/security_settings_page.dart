import 'package:flutter/material.dart';
import 'package:hourglass/views/pages/auth/forgot_password_page.dart';
import 'package:hourglass/services/auth_service.dart';
import 'package:hourglass/views/pages/sign_in_page.dart';

class SecuritySettingsPage extends StatefulWidget {
  const SecuritySettingsPage({super.key});

  @override
  State<SecuritySettingsPage> createState() => _SecuritySettingsPageState();
}

class _SecuritySettingsPageState extends State<SecuritySettingsPage> {
  bool _isLoading = true;
  String? _email;
  bool _hasPassword = false;

  @override
  void initState(){
    super.initState();
    _loadSecurityStatus();
  }

  Future<void> _loadSecurityStatus() async {
    try {
      final status = await AuthService().fetchSecurityStatus();

      if (!mounted) return;

      if (status != null) {
        _email = status['email'] as String?;
        _hasPassword = status['has_password'] as bool? ?? false;

      }
    } catch (e) {
      return;
    } finally {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
      });
    }
  }

  void _showConnectedAccount() {
    final signInMethod = _hasPassword ? 'Email & Password' : 'Google Sign-in only (no password)';

    showDialog(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          title: const Text('Connected Account'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(_email ?? 'Email not available.'),
              SizedBox(height: 12),
              const Text(
                'Sign-in Method',
                style: TextStyle(fontWeight: FontWeight.bold),
              ),
              Text(signInMethod),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: const Text('Close'),
            ),
          ],
        );
      }
    );
  }

  Future<void> _confirmLogoutAllDevices() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          title: const Text('Log Out of All Devices?'),
          content: const Text(
            'This will sign you out of all other devices as well as this one. '
                'You will need to log in again to access your account.',
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            TextButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Log Out All', style: TextStyle(color: Colors.red),),
            ),
          ],
        );
      }
    );

    if (confirmed != true) return;

    final logout = await AuthService().logoutAllDevices();

    if (!mounted) return;

    if (logout) {
      await AuthService.logout();
      Navigator.pushAndRemoveUntil(
        context,
        MaterialPageRoute(builder: (context) => SignInPage()), (Route<dynamic> route) => false,
      );
    } else {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Could not log out of all devices. Please try again.'),
          backgroundColor: Colors.red,
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Security & Password'),
      ),
      body: _isLoading ? const Center(
        child: CircularProgressIndicator(),
      ) : ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: ListTile(
              leading: Icon(Icons.password_sharp, color: Colors.blue,),
              title: Text('Change Password'),
              subtitle: Text('Set a new password'),
              trailing: Icon(Icons.keyboard_arrow_right),
              onTap: () {
                Navigator.push(
                    context,
                    MaterialPageRoute(
                        builder: (_) => const ForgotPasswordPage()
                    )
                );
              },
            ),
          ),
          Card(
            child: ListTile(
              leading: Icon(Icons.link_rounded, color: Colors.blue),
              title: Text('Connected Account'),
              subtitle: Text('View connected Google Account'),
              trailing: Icon(Icons.keyboard_arrow_right),
              onTap: _showConnectedAccount,
            ),
          ),
          Card(
            child: ListTile(
              leading: Icon(Icons.devices_outlined, color: Colors.blue),
              title: Text('Log Out Of All Devices'),
              subtitle: Text('Log out of all logged in devices'),
              trailing: Icon(Icons.keyboard_arrow_right),
              onTap: _confirmLogoutAllDevices,
            ),
          ),
          Card(
            child: ListTile(
              leading: Icon(Icons.delete_outline, color: Colors.red),
              title: Text('Delete Account'),
              subtitle: Text('Permanently delete your account'),
              trailing: Icon(Icons.keyboard_arrow_right),
              textColor: Theme.of(context).colorScheme.error,
              // onTap: ,
            ),
          ),
        ],
      ),
    );
  }
}
