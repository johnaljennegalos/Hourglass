from enum import nonmember
from getpass import fallback_getpass

from rest_framework import serializers
from .models import User, ConsultationSlot, Notification, ConsultationBooking, PasswordResetOTP, NotificationPreference
from django.db import transaction
from django.db.models import Q
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import make_password
from rest_framework.exceptions import AuthenticationFailed
from django.utils import timezone
from rest_framework.validators import UniqueTogetherValidator
from datetime import datetime
from datetime import timedelta


class UserGeneralSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'role',
            'address',
            'contact_number',
            'first_name',
            'last_name',
            'student_id',
            'course',
            'year_level',
            'section',
            'department',
            'specialization',
            'employee_id',
            'avatar'
        ]

        extra_kwargs = {
            'role' : {'read_only' : True},
            'student_id' : {'read_only' : True},
            'employee_id' : {'read_only' : True}
        }


class StudentRegistrationSerializer(serializers.ModelSerializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'password',
            'first_name',
            'last_name',
            # 'student_id',
            # 'course',
            # 'year_level',
            # 'section',
            # 'address',
            # 'contact_number',
        ]

        extra_kwargs = {
            'student_id': {'required': True},
            'course': {'required': True},
            'year_level': {'required': True},
            'section': {'required': True},
        }

    def create(self, validated_data):
        validated_data['role'] = 'ST'
        username = validated_data.pop('username')
        email = validated_data.pop('email')
        password = validated_data.pop('password')

        return User.objects.create_user(
            username=username,
            email=email,
            password=password,
            **validated_data
        )



class InstructorRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            # 'employee_id',
            'first_name',
            'last_name',
            'email',
            'password',
            # 'contact_number',
            # 'address',
            # 'department',
            # 'specialization'
        ]

        extra_kwargs = {
            'employee_id' : {'required' : True},
            'department' : {'required' : True}
        }

    def create(self, validated_data):
        validated_data['role'] = 'IN'
        password = validated_data.pop('password')
        email = validated_data.pop('email')
        username = validated_data.pop('username', email)

        return User.objects.create_user(
            username=username,
            email=email,
            password=password,
            **validated_data
        )

# The instructor is injected automatically in ViewSet when calling .perform_create(serializer).
#instructor form post/put/patch
class ConsultationSlotSerializer(serializers.ModelSerializer):
    repeat_weeks = serializers.IntegerField(
        write_only=True,
        required=False,
        default=1,
        min_value=1,
        max_value=20,
        help_text="Number of consecutive weeks to repeat this slot."
    )

    booked_count = serializers.SerializerMethodField()

    class Meta:
        model = ConsultationSlot
        fields = [
            'id',
            'teacher',
            'start_time',
            'end_time',
            'max_capacity',
            'location',
            'date',
            'repeat_weeks',
            'booked_count'
        ]

        extra_kwargs = {
            'teacher' : {'read_only' : True}
        }

    def get_booked_count(self, obj):
        return obj.bookings.filter(status__in=['PENDING', 'CONFIRMED']).count()

    def validate(self, attrs):
        start = attrs.get('start_time', getattr(self.instance, 'start_time', None))
        end = attrs.get('end_time', getattr(self.instance, 'end_time', None))
        date_val = attrs.get('date', getattr(self.instance, 'date', None))
        repeat_weeks = attrs.get('repeat_weeks', 1)
        now = timezone.localtime(timezone.now())

        if date_val < now.date():
            raise serializers.ValidationError({"date": "Cannot create or update a slot in the past."})

        if date_val == now.date() and start < now.time():
            raise serializers.ValidationError({"start_time": "Start time cannot be in the past."})

        if start >= end:
            raise serializers.ValidationError({"end_time": "End time must be strictly after start time."})

        request = self.context.get('request')
        teacher = request.user if request else None

        for week in range(repeat_weeks):
            target_date = date_val + timedelta(weeks=week)

            overlapping_slot = ConsultationSlot.objects.filter(
                teacher=teacher,
                date=target_date,
                is_deleted=False,
                start_time__lt=end,
                end_time__gt=start
            )

            if self.instance is not None:
                overlapping_slot = overlapping_slot.exclude(pk=self.instance.pk)

            if overlapping_slot.exists():
                raise serializers.ValidationError({
                    "non_field_errors": ["You already have an overlapping consultation slot for this time range."]
                })

        return attrs

    def create(self, validated_data):
        repeat_weeks = validated_data.pop('repeat_weeks', 1)
        base_date = validated_data.pop('date')

        validated_data['teacher'] = self.context['request'].user

        created_slots = []

        for week in range(repeat_weeks):
            slot_date = base_date + timedelta(weeks=week)
            slot = ConsultationSlot.objects.create(
                **validated_data,
                date=slot_date
            )
            created_slots.append(slot)

        return created_slots[0]


class ConsultationBookingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationBooking
        fields = '__all__'

        read_only_fields = ['student', 'status', 'created_at']

    def validate(self, attrs):

        if self.instance:
            if self.instance.status == 'CANCELLED':
                raise serializers.ValidationError({'status': 'Booking is already cancelled.'})
            return attrs

        slot = attrs.get('slot')
        if not slot:
            raise serializers.ValidationError({'slot': 'This field is required.'})

        if not slot.is_available or slot.is_deleted:
            raise serializers.ValidationError({'slot' : 'This consultation slot is no longer available.'})

        now = timezone.localtime(timezone.now())
        if slot.date < now.date() or (slot.date == now.date() and slot.start_time <= now.time()):
            raise serializers.ValidationError({"slot": "Cannot book a consultation slot that has already passed."})

        active_count = slot.bookings.exclude(status='CANCELLED').count()
        if active_count >= slot.max_capacity:
            raise serializers.ValidationError({'slot': 'This consultation slot has reached maximum capacity.'})

        user = self.context['request'].user
        # active_booking = slot.bookings.filter(status='CONFIRMED').count()
        has_active_booking = slot.bookings.filter(student=user).exclude(status__in=['CANCELLED', 'REJECTED']).exists()
        if has_active_booking:
            raise serializers.ValidationError({"slot": "You already have an active booking for this slot."})

        return attrs

class InstructorBookingDecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationBooking
        fields = [
            'id',
            'slot',
            'student',
            'status',
            'rejection_reason',
            'created_at',
            'updated_at'
        ]

    read_only_fields = ['id', 'slot', 'student', 'created_at', 'updated_at']

    def validate(self, attrs):
        if self.instance is None:
            raise serializers.ValidationError({"non_field_errors": ["Instance is required for decision updates."]})

        if self.instance.status != 'PENDING':
            raise serializers.ValidationError({'status': "Cannot make decision. Booking is already processed."})

        status = attrs.get('status')

        if status and status not in ['CONFIRMED', 'REJECTED']:
            raise serializers.ValidationError({'status': "Decision must be either CONFIRMED or REJECTED."})

        if status == 'REJECTED':
            reason = attrs.get('rejection_reason')
            if not reason or not reason.strip():
                raise serializers.ValidationError({'rejection_reason': "A rejection reason is required when declining a request."})

        if status == 'CONFIRMED':
            slot = self.instance.slot
            count = self.instance.slot.bookings.filter(status='CONFIRMED').count()

            if count >= slot.max_capacity:
                raise serializers.ValidationError({'slot': "Cannot confirm booking. This slot has reached max capacity."})

        return attrs

    def update(self, instance, validated_data):
        instance = super().update(instance, validated_data)

        if instance.status == 'CONFIRMED':
            confirmed_count = instance.slot.bookings.filter(status='CONFIRMED').count()

            if confirmed_count >= instance.slot.max_capacity and instance.slot.is_available:
                instance.slot.is_available = False
                instance.slot.save(update_fields=['is_available'])

        return instance


class InstructorBookingDetailSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source='student.first_name', read_only=True)
    last_name = serializers.CharField(source='student.last_name', read_only=True)
    student_email = serializers.CharField(source='student.email', read_only=True)
    slot_date = serializers.DateField(source='slot.date', read_only=True)
    slot_start_time = serializers.TimeField(source='slot.start_time', read_only=True)
    slot_end_time = serializers.TimeField(source='slot.end_time', read_only=True)
    slot_location = serializers.CharField(source='slot.location', read_only=True)
    student_avatar = serializers.ImageField(source='student.avatar', read_only=True)

    class Meta:
        model = ConsultationBooking
        fields = [
            'id',
            'slot',
            'student',
            'status',
            'reason',
            'rejection_reason',
            'created_at',
            'updated_at',
            'first_name',
            'last_name',
            'student_email',
            'slot_date',
            'slot_start_time',
            'slot_end_time',
            'slot_location',
            'student_avatar',
        ]

        read_only_fields = fields





#for UI display for both student and insturcotr(GET)
class ConsultationSlotDetailSerializer(serializers.ModelSerializer):
    teacher = UserGeneralSerializer(read_only=True)

    class Meta:
        model = ConsultationSlot
        fields = [
            'id',
            'teacher',
            'start_time',
            'end_time',
            'max_capacity',
            'location',
            'date',

        ]

class StudentBookingHistorySerializer(serializers.ModelSerializer):
    slot = ConsultationSlotDetailSerializer(read_only=True)
    is_past_slot = serializers.SerializerMethodField()

    class Meta:
        model = ConsultationBooking
        fields = [
            'id',
            'slot',
            'status',
            'reason',
            'rejection_reason',
            'created_at',
            'is_past_slot',
        ]

    def get_is_past_slot(self, obj):
        end_time = datetime.combine(obj.slot.date, obj.slot.end_time)
        aware_end_time = timezone.make_aware(end_time)

        if aware_end_time < timezone.now():
            print('Slot time is in the past')
            return True
        return False


class InstructorRosterSerializer(serializers.ModelSerializer):
    student = UserGeneralSerializer(read_only=True)

    class Meta:
        model = ConsultationBooking
        fields = [
            'id',
            'student',
            'status',
            'created_at'
        ]

class AttendanceUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsultationBooking
        fields = [
            'status'
        ]

    def validate(self, attrs):
        status = attrs.get('status')
        state = self.instance.status
        date = self.instance.slot.date
        end_time = self.instance.slot.end_time
        naive_slot_time = datetime.combine(date, end_time)
        aware_slot_time = timezone.make_aware(naive_slot_time)

        if status not in ['COMPLETED', 'NO SHOW']:
            raise serializers.ValidationError({'status' : 'Cannot modify confirmed or cancelled appointment.'})

        if state == 'CANCELLED' or state == 'COMPLETED' or state == 'NO SHOW':
            raise serializers.ValidationError({'status' : 'Cannot modify finalized appointment'})

        if aware_slot_time > timezone.now():
            raise serializers.ValidationError({'status' : 'Cannot mark attendance for a future consultation slot.'})

        return attrs




#for student post/put/patch
# class AppointmentSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Appointment
#         fields = [
#             'id',
#             'student',
#             'slot',
#             'status',
#             'reason',
#         ]
#
#         extra_kwargs = {
#             'student' : {'read_only' : True},
#             'status' : {'read_only' : True}
#         }
#
#     def validate(self, attrs):
#         request = self.context.get('request')
#         user = request.user
#         slot = attrs.get('slot', getattr(self.instance, 'slot', None))
#
#         if not slot:
#             raise serializers.ValidationError('A valid consultation slot is required')
#
#         if user.role != 'ST':
#             raise serializers.ValidationError("Only students can book consultation slots.")
#
#         with transaction.atomic():
#             locked_slot = ConsultationSlot.objects.select_for_update().get(id=slot.id)
#
#             if locked_slot.is_deleted or not locked_slot.is_available:
#                 raise serializers.ValidationError({"slot": "This consultation slot is no longer available."})
#
#             existing_booking = Appointment.objects.filter(
#                 slot=locked_slot,
#                 student=user
#             ).filter(
#                 Q(status='PENDING') | Q(status='APPROVED')
#             )
#
#             if self.instance:
#                 existing_booking = existing_booking.exclude(pk=self.instance.pk)
#
#             if existing_booking.exists():
#                 raise serializers.ValidationError('You already have an active booking')
#
#             if not self.instance:
#                 active_bookings_count = Appointment.objects.filter(
#                     slot=locked_slot
#                 ).filter(
#                     Q(status='PENDING') | Q(status='APPROVED')
#                 ).count()
#
#                 if active_bookings_count >= locked_slot.max_capacity:
#                     raise serializers.ValidationError({"slot": "This slot has reached its maximum capacity."})
#
#         return attrs
#
#     def create(self, validated_data):
#         validated_data['student'] = self.context['request'].user
#         return super().create(validated_data)


#for student/instructor UI (GET)
# class AppointmentDetailSerializer(serializers.ModelSerializer):
#     student = UserGeneralSerializer(read_only=True)
#
#     slot = ConsultationSlotDetailSerializer(read_only=True)
#
#     class Meta:
#         model = Appointment
#         fields = [
#             'id',
#             'student',
#             'slot',
#             'status',
#             'reason',
#             'rejection_reason',
#             'created_at',
#             'updated_at',
#         ]

#both for student and instructors UI, also both for GET or PATCH
# class NotificationSerializer(serializers.ModelSerializer):
#     booking = ConsultationSlotDetailSerializer(read_only=True)
#
#     class Meta:
#         model = Notification
#         fields = [
#             'id',
#             'recipient',
#             'booking',
#             'title',
#             'message',
#             'is_read',
#             'created_at'
#         ]
#
#         extra_kwargs = {
#             'recipient' : {'read_only' : True},
#             'title' : {'read_only' : True},
#             'message' : {'read_only' : True},
#             # 'is_read' : {'read_only' : True}
#         }


class ChangePasswordSerializer(serializers.Serializer):
    #data will come from views in json request.data
    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True)

    def validate_old_password(self, value):
        user = self.context['request'].user

        if not user or not user.is_authenticated:
            raise serializers.ValidationError({'non_field_errors' : ['User must be authenticated']})

        if not user.check_password(value):
            raise serializers.ValidationError('Your current password was entered incorrectly')

        return value

    def validate_new_password(self, value):
        user = self.context['request'].user
        user_obj = user if user and user.is_authenticated else None
        validate_password(value, user=user_obj)
        return value

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class SignInSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, write_only=True)
    password = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')

        if not username or not password:
            raise serializers.ValidationError({'error' : 'Must include both username and password.'})

        user = authenticate(
            request=self.context.get('request'),
            username=username,
            password=password
        )

        if not user:
            raise serializers.ValidationError({'error' : 'Unable to login with provided credentials.'})

        if not user.is_active:
            raise serializers.ValidationError({'error' : 'User account is disabled.'})

        if getattr(user, 'role', None) not in ['ST', 'IN']:
            raise serializers.ValidationError({'error' : 'User is unauthorized.'})

        attrs['user'] = user
        return attrs


class StudentLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, write_only=True)
    password = serializers.CharField(required=True, write_only=True)


    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')

        if username and password:
            user = authenticate(
                request=self.context.get('request'),
                username=username,
                password=password
            )

            if not user:
                raise serializers.ValidationError({'error' : 'Unable to login with provided credentials'})

            if getattr(user, 'role', None) != 'ST':
                raise serializers.ValidationError({'error' : 'Only user with ST role are allowed'})

        else:
            raise serializers.ValidationError({'error' : 'Must include both username and password'})

        attrs['user'] = user
        return attrs


class InstructorLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True, write_only=True)
    password = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        username = attrs.get('username')
        password = attrs.get('password')

        if username and password:
            user = authenticate(
                request=self.context.get('request'),
                username=username,
                password=password
            )

            if not user:
                raise AuthenticationFailed('Unable to login with provided credentials')

            if getattr(user, 'role', None) != 'IN':
                raise AuthenticationFailed('Only user with IN role are allowed')

        else:
            raise serializers.ValidationError({'error' : 'Must include both username and password'})

        attrs['user'] = user
        return attrs


class InstructorPublicProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'first_name',
            'last_name',
            'contact_number',
            'department',
            'specialization',
            'avatar'
        ]


class StudentSelfProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id',
            'first_name',
            'last_name',
            'email',
            'student_id',
            'course',
            'year_level',
            'section',
            'address',
            'contact_number',
            'role',
            'avatar',
        ]

        read_only_fields = ['id', 'role']

    def validate_email(self, value):
        email = value.strip().lower()
        current_user = self.instance or (
            self.context.get('request').user if self.context.get('request') else None
        )
        qs = User.objects.filter(email__iexact=email)
        if current_user and current_user.pk:
            qs = qs.exclude(pk=current_user.pk)
        if qs.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return email

    def validate_student_id(self, value):
        if self.instance and self.instance.student_id and self.instance.student_id != value:
            raise serializers.ValidationError("Student ID cannot be modified once set.")
        return value
        
        
        
class StudentProfileMetricsSerializer(serializers.ModelSerializer):
    student = UserGeneralSerializer(source='*', read_only=True)
    metrics = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'student',
            'metrics'
        ]

    def get_metrics(self, obj):
        fallback_metrics = {
            'total_consultations': 0,
            'incoming_consultations': 0,
            'completed_consultations': 0,
            'no_show_consultations': 0
        }

        metrics_data = self.context.get(
            'metrics', fallback_metrics
        )

        return metrics_data


class InstructorAttendanceSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(
        choices=[
            ('COMPLETED', 'Completed'),
            ('NO SHOW', 'No Show')
        ]
    )

    class Meta:
        model = ConsultationBooking
        fields = ['id', 'status']
        read_only_fields = ['id']

    def validate(self, attrs):
        booking = self.instance
        now_local = timezone.localtime(timezone.now())
        current_date = now_local.date()
        current_time = now_local.time()

        if booking.status != 'CONFIRMED':
            raise serializers.ValidationError({'status' : 'Attendance can only be marked for confirmed.'})

        slot = booking.slot
        is_past_date = slot.date < current_date
        is_past_time_today = (slot.date == current_date) and (slot.end_time <= current_time)

        if not (is_past_date or is_past_time_today):
            raise serializers.ValidationError({'status' : 'Cannot mark attendance for a consultation that has not concluded yet.'})

        return attrs


class InstructorAnalyticsSerializer(serializers.Serializer):
    total_consultations = serializers.IntegerField(read_only=True)
    completed_consultations = serializers.IntegerField(read_only=True)
    no_show_consultations = serializers.IntegerField(read_only=True)
    cancelled_consultations = serializers.IntegerField(read_only=True)
    upcoming_confirmed_count = serializers.IntegerField(read_only=True)
    completion_rate = serializers.FloatField(read_only=True)
    total_hours_consulted = serializers.FloatField(read_only=True)


class InstructorSelfProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            'id',
            'first_name',
            'last_name',
            'email',
            'address',
            'contact_number',
            'department',
            'specialization',
            'employee_id',
            'role',
            'avatar'
        ]

        read_only_fields = ['id', 'email', 'role']

    def validate_employee_id(self, value):
        if self.instance and self.instance.employee_id and self.instance.employee_id != value:
            raise serializers.ValidationError("Employee ID cannot be modified once set.")
        return value


class NotificationBookingSlotSerializer(serializers.ModelSerializer):
    slot_teacher = serializers.ReadOnlyField(source='slot.teacher.id')
    student_user_id = serializers.ReadOnlyField(source='student.id')
    student_number = serializers.ReadOnlyField(source='student.student_id')
    student_name = serializers.SerializerMethodField()
    student_course = serializers.ReadOnlyField(source='student.course')
    student_year_level = serializers.ReadOnlyField(source='student.year_level')
    student_section = serializers.ReadOnlyField(source='student.section')
    slot_max_capacity = serializers.ReadOnlyField(source='slot.max_capacity')
    slot_is_available = serializers.ReadOnlyField(source='slot.is_available')
    slot_date = serializers.ReadOnlyField(source='slot.date')
    slot_start_time = serializers.ReadOnlyField(source='slot.start_time')
    slot_end_time = serializers.ReadOnlyField(source='slot.end_time')
    slot_location = serializers.ReadOnlyField(source='slot.location')

    class Meta:
        model = ConsultationBooking
        fields = [
            'id',
            'status',
            'reason',
            'slot_teacher',
            'student_user_id',
            'student_number',
            'student_name',
            'student_course',
            'student_year_level',
            'student_section',
            'slot_teacher',
            'slot_max_capacity',
            'slot_is_available',
            'slot_date',
            'slot_start_time',
            'slot_end_time',
            'slot_location'
        ]

    def get_student_name(self, obj):
        if not obj.student:
            return None

        full_name = obj.student.get_full_name().strip()

        return full_name or obj.student.username


class NotificationSerializer(serializers.ModelSerializer):
    booking_details = NotificationBookingSlotSerializer(source='booking', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id',
            'recipient',
            'booking',
            'booking_details',
            'title',
            'message',
            'is_read',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'recipient',
            'booking',
            'booking_details',
            'title',
            'message',
            'created_at',
        ]


class NotificationMarkReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ['id', 'is_read']
        read_only_fields = ['id']


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ['in_app_enabled', 'email_enabled', 'push_enabled', 'updated_at']
        read_only_fields = ['updated_at']


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()

class PasswordResetConfirmSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(regex=r"^\d{6}$", error_messages={"invalid": "Enter a valid 6-digit code."})
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate_new_password(self, value):
        validate_password(value)
        return value


class GoogleAuthSerializer(serializers.Serializer):
    id_token = serializers.CharField(required=True, allow_blank=False)
    role = serializers.ChoiceField(
        choices = ['ST', 'IN'],
        required=False,
        allow_null=True,
    )