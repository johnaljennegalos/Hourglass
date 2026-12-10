import 'package:flutter/material.dart';
import 'package:hourglass/services/auth_service.dart';
import 'package:lottie/lottie.dart';
import 'package:hourglass/views/pages/student/student_registration_page.dart';
import 'package:hourglass/views/pages/instructor/instructor_registration_page.dart';
import 'package:hourglass/views/pages/student/student_dashboard.dart';
import 'package:hourglass/views/pages/instructor/instructor_dashboard.dart';

class RoleSelectionPage extends StatefulWidget {
  final String? googleIdToken;
  final String? email;
  final String? firstname;
  final String? lastname;
  const RoleSelectionPage({super.key, this.googleIdToken, this.email, this.firstname, this.lastname});

  @override
  State<RoleSelectionPage> createState() => _RoleSelectionPageState();
}

class _RoleSelectionPageState extends State<RoleSelectionPage> {

  bool _isLoading = false;

  Future<void> _onRoleSelected(String role) async {
    if (widget.googleIdToken == null) {
      if (role == 'ST') {
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (context) {
              return StudentRegistrationPage();
            },
          ),
        );
      }

      if (role == 'IN') {
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(
            builder: (context) {
              return InstructorRegistrationPage();
            },
          ),
        );
      }
    } else {
      setState(() {
        _isLoading = true;
      });

      try{
        await AuthService.authenticateWithGoogle(widget.googleIdToken!, role);

        if (!mounted) return;

        if (role == 'ST') {
          Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (context) => const StudentDashboard()),
                (Route<dynamic> route) => false,
          );
        }

        if (role == 'IN') {
          Navigator.pushAndRemoveUntil(
            context,
            MaterialPageRoute(builder: (context) => const InstructorDashboard()),
                (Route<dynamic> route) => false,
          );
        }
      } catch (e) {
        if (!mounted) return;

        final errorMessage = e.toString().replaceFirst('Exception: ', '');

        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(errorMessage),
            backgroundColor: Colors.red,
          ),
        );
      } finally {
        if (mounted) {
          setState(() {
            _isLoading = false;
          });
        }
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 30.0, vertical: 20.0),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                SizedBox(height: 40.0,),
                Lottie.asset('assets/lotties/role_select.json'),
                SizedBox(height: 10.0),
                Text(  widget.firstname?.isNotEmpty == true
                    ? 'Hi ${widget.firstname}, please select your role.'
                    : 'Hi, please select your role.', style: TextStyle(
                    fontWeight: FontWeight.normal,
                    fontSize: 16.0,
                    color: Colors.black54,
                    height: 1.4
                ),
                  textAlign: TextAlign.center,
                ),
                SizedBox(height: 30.0),
                OutlinedButton.icon(
                  onPressed: _isLoading ? null : () => _onRoleSelected('ST'),
                  icon: const Icon(Icons.school_rounded, size: 22.0),
                  label: const Text('Student'),
                  style: OutlinedButton.styleFrom(
                    minimumSize: Size(double.infinity, 50.0),
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12.0)
                    ),
                    backgroundColor: Color(0xFF2563EB),
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: Colors.blue, width: 1.0),
                  ),
                ),
                SizedBox(height: 20.0),
                OutlinedButton.icon(
                  onPressed: _isLoading ? null : () => _onRoleSelected('IN'),
                  icon: const Icon(Icons.cast_for_education, color: Colors.black),
                  label: const Text('Instructor', style: TextStyle(color: Colors.black),),
                  style: OutlinedButton.styleFrom(
                    minimumSize: Size(double.infinity, 50.0),
                    shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(12.0)
                    ),
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: Colors.black, width: 1.0),
                  ),
                ),
              ],
            ),
          ),
      ),
    );
  }
}
