from gc import get_objects
from logging import raiseExceptions

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from google.oauth2 import id_token
from rest_framework.permissions import AllowAny
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.auth.transport import requests
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import generics, mixins
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

from django.contrib.auth import get_user_model
from django.db.models import Q, Count
from django.utils import timezone
from datetime import datetime, timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from fcm_django.models import FCMDevice



from .serializers import StudentLoginSerializer, StudentRegistrationSerializer, InstructorLoginSerializer, InstructorRegistrationSerializer, InstructorPublicProfileSerializer, ConsultationSlotSerializer, ConsultationBookingSerializer, ConsultationSlotDetailSerializer, StudentBookingHistorySerializer, InstructorRosterSerializer, AttendanceUpdateSerializer, StudentProfileMetricsSerializer, InstructorBookingDetailSerializer, InstructorBookingDecisionSerializer, InstructorAttendanceSerializer, InstructorAnalyticsSerializer, InstructorSelfProfileSerializer, SignInSerializer, NotificationSerializer, StudentSelfProfileSerializer, NotificationMarkReadSerializer, PasswordResetRequestSerializer, PasswordResetConfirmSerializer, GoogleAuthSerializer, NotificationPreferenceSerializer

from .permissions import IsStudent, IsInstructor
from .models import User, ConsultationSlot, ConsultationBooking, Notification, PasswordResetOTP, NotificationPreference, DeviceToken
from .notifications import send_notification


class SignInView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SignInSerializer(data=request.data, context={'request' : request})

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'role': user.role,
            'user_id': user.id,
            'username': user.username,
        }, status=status.HTTP_200_OK)


class StudentLoginView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        serializer = StudentLoginSerializer(data=request.data, context={'request' : request})

        if not serializer.is_valid():
            if 'password' in serializer.errors or 'username' in serializer.errors:
                return Response(serializer.errors, status.HTTP_400_BAD_REQUEST)
            return Response(serializer.errors, status.HTTP_401_UNAUTHORIZED)

        user = serializer.validated_data['user']

        refresh = RefreshToken.for_user(user)

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'role' : user.role
        }, status=status.HTTP_200_OK)


class StudentRegisterView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = StudentRegistrationSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class InstructorLoginView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = InstructorLoginSerializer(data=request.data, context={'request' : request})

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        user = serializer.validated_data['user']

        if user is None:
            return Response({'errors' : 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

        if user.role != 'IN':
            return Response({'error' : 'Account is not registered as Instructor'}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)

        return Response({
            'access': str(refresh.access_token),
            'refresh': str(refresh),
            'role' : user.role
        }, status=status.HTTP_200_OK)


class InstructorRegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = InstructorRegistrationSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        serializer.save()

        return Response(serializer.data, status=status.HTTP_201_CREATED)


User = get_user_model()

class InstructorListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = InstructorPublicProfileSerializer

    def get_queryset(self):
        queryset = User.objects.filter(role='IN')

        search_queryset = self.request.query_params.get('search', '').strip()

        if search_queryset:
            queryset = queryset.filter(
                Q(first_name__icontains=search_queryset) |
                Q(last_name__icontains=search_queryset) |
                Q(department__icontains=search_queryset) |
                Q(specialization__icontains=search_queryset)
            )
        else:
            student_dept = self.request.user.department

            if student_dept:
                queryset = queryset.filter(department=student_dept)
            else:
                return User.objects.none()

        return queryset


class InstructorDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = InstructorPublicProfileSerializer
    queryset = User.objects.filter(role='IN')


class ConsultationSlotListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = ConsultationSlotSerializer

    def get_queryset(self):
        return ConsultationSlot.objects.filter(teacher=self.request.user, is_deleted=False).order_by('date', 'start_time')


    def perform_create(self, serializer):
        serializer.save(teacher=self.request.user)


class ConsultationSlotDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = ConsultationSlotSerializer

    def get_queryset(self):
        return ConsultationSlot.objects.filter(teacher=self.request.user, is_deleted=False)

    def perform_destroy(self, instance):
        instance.soft_delete()

class AvailableSlotListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = ConsultationSlotDetailSerializer

    def get_queryset(self):
        queryset = ConsultationSlot.objects.filter(is_available=True, is_deleted=False, date__gte=timezone.localtime(timezone.now()).date())

        teacher_id = self.request.query_params.get('teacher_id')

        if teacher_id:
            queryset = queryset.filter(teacher_id=teacher_id)
        return queryset


class ConsultationBookingListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = ConsultationBookingSerializer

    def get_queryset(self):
        return ConsultationBooking.objects.filter(student=self.request.user)

    def perform_create(self, serializer):
        booking = serializer.save(student=self.request.user)
        slot = booking.slot
        # Notification.objects.create(
        #     recipient=slot.teacher,
        #     booking=booking,
        #     title='New Consultation Request',
        #     message=(
        #         f"{booking.student.first_name} {booking.student.last_name} "
        #         f"requested a consultation on {slot.date} at {slot.start_time.strftime('%I:%M %p')}."
        #     ),
        # )
        send_notification(
            recipient=slot.teacher,
            booking=booking,
            title='New Consultation Request',
            message=(
                f"{booking.student.first_name} {booking.student.last_name} "
                f"requested a consultation on {slot.date} at {slot.start_time.strftime('%I:%M %p')}."
            ),
        )

class ConsultationBookingCancelView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = ConsultationBookingSerializer

    def get_queryset(self):
        return ConsultationBooking.objects.filter(student=self.request.user, status__in=['PENDING', 'CONFIRMED']).select_related('slot')

    def perform_update(self, serializer):
        booking = serializer.save(status='CANCELLED')
        slot = booking.slot
        # Notification.objects.create(
        #     recipient=slot.teacher,
        #     booking=booking,
        #     title="Booking Cancelled",
        #     message=(
        #         f"{booking.student.first_name} {booking.student.last_name} "
        #         f"cancelled their consultation on {slot.date} at {slot.start_time.strftime('%I:%M %p')}."
        #     ),
        # )
        send_notification(
            recipient=slot.teacher,
            booking=booking,
            title="Booking Cancelled",
            message=(
                f"{booking.student.first_name} {booking.student.last_name} "
                f"cancelled their consultation on {slot.date} at {slot.start_time.strftime('%I:%M %p')}."
            ),
        )


class StudentBookingHistoryView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = StudentBookingHistorySerializer

    def get_queryset(self):
        return ConsultationBooking.objects.filter(student=self.request.user)


class InstructorRosterView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorRosterSerializer

    def get_queryset(self):
        return ConsultationBooking.objects.filter(slot__teacher=self.request.user)


class AttendanceUpdateView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = AttendanceUpdateSerializer
    
    http_method_names = ['patch', 'put']

    def get_queryset(self):
        return ConsultationBooking.objects.filter(slot__teacher=self.request.user)
    

class StudentProfileMetricView(APIView):
    permission_classes = [IsAuthenticated, IsStudent]

    def get(self, request):
        today = timezone.localtime(timezone.now()).date()

        metrics_data = ConsultationBooking.objects.filter(
            student=request.user
        ).aggregate(
            total_consultations=Count('id'),
            incoming_consultations=Count('id', filter=Q(status__in=['PENDING', 'CONFIRMED'], slot__date__gte=today)),
            completed_consultations=Count('id', filter=Q(status='COMPLETED')),
            no_show_consultations=Count('id', filter=Q(status='NO SHOW'))
        )

        serializers = StudentProfileMetricsSerializer(request.user, context={'request' : request, 'metrics' : metrics_data})

        return Response(serializers.data, status=status.HTTP_200_OK)

#GET and POST
class InstructorSlotListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = ConsultationSlotSerializer

    def get_queryset(self):
        return ConsultationSlot.objects.filter(teacher=self.request.user, is_deleted=False).order_by('date', 'start_time')

    def perform_create(self, serializer):
        serializer.save(teacher=self.request.user)



#GET PATCH DELETE
class InstructorSlotDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = ConsultationSlotSerializer

    def get_queryset(self):
        return ConsultationSlot.objects.filter(teacher=self.request.user)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        has_active_booking = ConsultationBooking.objects.filter(status__in=['PENDING', 'CONFIRMED'], slot=instance)

        if has_active_booking.exists():
            return Response({"detail": "Cannot delete or cancel a slot that has active student bookings."},
                            status=status.HTTP_400_BAD_REQUEST
                            )
        instance.is_deleted = True
        instance.save()

        return Response(status=status.HTTP_204_NO_CONTENT)


class InstructorBookingListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorBookingDetailSerializer

    def get_queryset(self):
        queryset = ConsultationBooking.objects.filter(slot__teacher=self.request.user, slot__is_deleted=False).select_related('slot', 'student')

        status_param = self.request.query_params.get('status')
        if status_param:
            queryset = queryset.filter(status=status_param.upper())

        return queryset.order_by('-created_at')


class InstructorBookingDecisionView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorBookingDecisionSerializer
    http_method_names = ['patch']

    def get_queryset(self):
        return ConsultationBooking.objects.filter(slot__teacher=self.request.user, slot__is_deleted=False, status='PENDING').select_related('slot', 'student')

    def perform_update(self, serializer):
        booking = serializer.save()
        slot = booking.slot
        teacher_name = f'{slot.teacher.first_name} {slot.teacher.last_name}'

        if booking.status == 'CONFIRMED':
            # Notification.objects.create(
            #     recipient=booking.student,
            #     booking=booking,
            #     title="Booking Confirmed",
            #     message=f"Your consultation with {teacher_name} on {slot.date} at {slot.start_time.strftime('%I:%M %p')} has been confirmed.",
            # )
            send_notification(
                recipient=booking.student,
                booking=booking,
                title="Booking Confirmed",
                message=f"Your consultation with {teacher_name} on {slot.date} at {slot.start_time.strftime('%I:%M %p')} has been confirmed.",
            )
        elif booking.status == 'REJECTED':
            # Notification.objects.create(
            #     recipient=booking.student,
            #     booking=booking,
            #     title="Booking Declined",
            #     message=f"Your consultation with {teacher_name} on {slot.date} was declined. Reason: {booking.rejection_reason}",
            # )
            send_notification(
                recipient=booking.student,
                booking=booking,
                title="Booking Declined",
                message=f"Your consultation with {teacher_name} on {slot.date} was declined. Reason: {booking.rejection_reason}",
            )



class InstructorBookingAttendanceView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorAttendanceSerializer
    http_method_names = ['patch']

    def get_queryset(self):
        return ConsultationBooking.objects.filter(slot__teacher=self.request.user).select_related('slot', 'student')

    def perform_update(self, serializer):
        booking = serializer.save()
        slot = booking.slot
        teacher_name = f"{slot.teacher.first_name} {slot.teacher.last_name}"

        if booking.status == 'COMPLETED':
            # Notification.objects.create(
            #     recipient=booking.student,
            #     booking=booking,
            #     title="Consultation Completed",
            #     message=f"Your consultation with {teacher_name} on {slot.date} has been marked as completed.",
            # )
            send_notification(
                recipient=booking.student,
                booking=booking,
                title="Consultation Completed",
                message=f"Your consultation with {teacher_name} on {slot.date} has been marked as completed.",
            )
        elif booking.status == 'NO SHOW':
            # Notification.objects.create(
            #     recipient=booking.student,
            #     booking=booking,
            #     title="Marked as No Show",
            #     message=f"You were marked as a no-show for your consultation with {teacher_name} on {slot.date}.",
            # )
            send_notification(
                recipient=booking.student,
                booking=booking,
                title="Marked as No Show",
                message=f"You were marked as a no-show for your consultation with {teacher_name} on {slot.date}.",
            )

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data, status=status.HTTP_200_OK)


class InstructorAnalyticsView(APIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorAnalyticsSerializer

    def get(self, request):
        user = request.user
        now = timezone.now()
        current_date = now.date()
        current_time = now.time()

        base_query = ConsultationBooking.objects.filter(slot__teacher=user)

        metrics = base_query.aggregate(
            total_consultations=Count('id'),
            completed_consultations=Count('id', filter=Q(status='COMPLETED')),
            no_show_consultations=Count('id', filter=Q(status='NO SHOW')),
            cancelled_consultations=Count('id', filter=Q(status__in=['CANCELLED', 'REJECTED'])),
            upcoming_confirmed_count=Count(
                'id',
                filter=Q(status='CONFIRMED') & (
                    Q(slot__date__gt=current_date) |
                    Q(slot__date=current_date, slot__start_time__gt=current_time)
                )
            )
        )

        completed_consultations = base_query.filter(status='COMPLETED').select_related('slot')

        total_seconds = 0.00

        for bookings in completed_consultations:
            slot_date = bookings.slot.date
            start_time = bookings.slot.start_time
            end_time = bookings.slot.end_time

            start_datetime = datetime.combine(slot_date, start_time)
            end_datetime = datetime.combine(slot_date, end_time)

            if end_datetime < start_datetime:
                end_datetime += timedelta(days=1)

            duration = end_datetime - start_datetime

            total_seconds += duration.total_seconds()

        final_hours = round(total_seconds / 3600.0, 2)

        total_consultations = metrics['completed_consultations'] + metrics['no_show_consultations']

        if total_consultations > 0:
            rate = round((metrics['completed_consultations'] / total_consultations) * 100.0, 2)
        else:
            rate = 0.00

        analytics_payload = {
            'total_consultations': metrics['total_consultations'],
            'completed_consultations': metrics['completed_consultations'],
            'no_show_consultations': metrics['no_show_consultations'],
            'cancelled_consultations': metrics['cancelled_consultations'],
            'upcoming_confirmed_count': metrics['upcoming_confirmed_count'],
            'completion_rate': rate,
            'total_hours_consulted': final_hours,
        }

        serializers = InstructorAnalyticsSerializer(analytics_payload)
        # serializers.is_valid(raise_exception=True)
        return Response(serializers.data, status=status.HTTP_200_OK)


class InstructorProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsInstructor]
    serializer_class = InstructorSelfProfileSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_object(self):
        return self.request.user




class logoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh_token')

        if not refresh_token:
            return Response({'error': 'Token was not provided in the request body.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response({'detail': 'Successfully logged out.'}, status=status.HTTP_205_RESET_CONTENT)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class StudentProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsStudent]
    serializer_class = StudentSelfProfileSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_object(self):
        return self.request.user




class NotificationListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user).select_related('booking__slot', 'booking__slot__teacher')


class NotificationUnreadCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        count = Notification.objects.filter(recipient=request.user, is_read=False).count()

        return Response({'unread_count': count}, status=status.HTTP_200_OK)


class NotificationMarkReadView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = NotificationMarkReadSerializer
    http_method_names = ['patch', 'put']

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    def perform_update(self, serializer):
        serializer.save(is_read=True)


class NotificationMarkAllReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        updated_count = Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return Response({'detail': 'All notifications marked as read.', 'updated_count': updated_count}, status=status.HTTP_200_OK)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data['email'].strip().lower()

        user = User.objects.filter(email__iexact=email, is_active=True).first()

        if user:
            _, otp = PasswordResetOTP.create_for_user(user)
            send_mail(
                subject="Your Hourglass Password Reset Code",
                message=f"Your Hourglass password reset code is {otp}. It expires in 10 minutes.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

        return Response({"detail": "If an account with that email exists, a reset code has been sent."}, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email'].strip().lower()
        code = serializer.validated_data['code']
        new_password = serializer.validated_data['new_password']

        user = User.objects.filter(email__iexact=email, is_active=True).first()
        otp_obj = None

        if user:
            otp_obj = PasswordResetOTP.objects.filter(user=user, is_used=False).order_by('-created_at').first()

        if not user or not otp_obj or not otp_obj.verify_code(code):
            return Response({"detail": "Invalid or expired reset code."}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            otp_obj.is_used = True
            otp_obj.save(update_fields=['is_used'])
            user.set_password(new_password)
            user.save(update_fields=['password'])

        return Response({"detail": "Password has been reset successfully."}, status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = GoogleAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token = serializer.validated_data['id_token']

        try:
            idinfo = id_token.verify_oauth2_token(
                token,
                requests.Request(),
                settings.GOOGLE_WEB_CLIENT_ID
            )
        except ValueError:
            return Response(
                {"detail": "Invalid or expired Google token."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not idinfo.get("email_verified"):
            return Response(
                {"detail": "Google email address is not verified."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = idinfo["email"].lower()
        first_name = idinfo.get("given_name", "")
        last_name = idinfo.get("family_name", "")


        user = User.objects.filter(email=email).first()

        if user is not None:
            if not user.is_active:
                return Response(
                    {"detail": "This account has been deactivated. Please contact support."},
                    status=status.HTTP_403_FORBIDDEN
                )

            refresh = RefreshToken.for_user(user)
            return Response(
                {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'needs_role_selection': False,
                    'id': user.id,
                    'role': user.role
                },
                status=status.HTTP_200_OK
            )


        role = serializer.validated_data.get('role')
        if role:
            user = User.objects.create_user(
                email=email,
                first_name=first_name,
                last_name=last_name,
                role=role,
                password=None,
                username=email
            )

            user.set_unusable_password()
            user.save()
            refresh = RefreshToken.for_user(user)
            return Response(
                {
                    'access': str(refresh.access_token),
                    'refresh': str(refresh),
                    'needs_role_selection': False,
                    'id': user.id,
                    'role': user.role
                },
                status=status.HTTP_200_OK
            )

        return Response(
            {
                'needs_role_selection': True,
                'email': email,
                'first_name': first_name,
                'last_name': last_name,
            },
            status=status.HTTP_200_OK
        )


class NotificationPreferenceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
        serializer = NotificationPreferenceSerializer(pref)

        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request):
        pref, _ = NotificationPreference.objects.get_or_create(user=request.user)
        serializer = NotificationPreferenceSerializer(pref, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data, status=status.HTTP_200_OK)


class RegisterEndpoint(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get('token')
        if not token:
            return Response({'error': 'Token is required'}, status=400)

        DeviceToken.objects.update_or_create(
            token=token, defaults={"user": request.user}
        )

        return Response(
            {"detail": "Device token registered successfully."},
            status=status.HTTP_200_OK,
        )


class UnregisterEndpoint(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        token = request.data.get('token')
        if token:
            DeviceToken.objects.filter(
                token=token, user=request.user
            ).delete()

        return Response(
            {"detail": "Device token unregistered successfully."},
            status=status.HTTP_200_OK,
        )



class SecurityStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {'email' : request.user.email, 'has_password' : request.user.has_usable_password()},
            status=status.HTTP_200_OK
        )


class LogoutAllDevicesView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        tokens = OutstandingToken.objects.filter(user=request.user)

        for token in tokens:
            BlacklistedToken.objects.get_or_create(token=token)

        deleted_devices, _ = DeviceToken.objects.filter(user=request.user).delete()

        return Response(
            {"detail": "Logged out of all devices."},
            status=status.HTTP_200_OK
        )
