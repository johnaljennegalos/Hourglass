from .models import NotificationPreference, Notification, DeviceToken
from django.core.mail import send_mail
from django.conf import settings
import firebase_admin
from firebase_admin import messaging


def send_notification(recipient, title, message, booking=None):
    pref, _ = NotificationPreference.objects.get_or_create(user=recipient)

    if pref.in_app_enabled:
        Notification.objects.create(recipient=recipient, booking=booking, title=title, message=message)

    if pref.email_enabled and recipient.email:
        send_mail(subject=title, message=message, from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[recipient.email], fail_silently=True)

    if pref.push_enabled and firebase_admin._apps:
        tokens = list(DeviceToken.objects.filter(user=recipient).values_list('token', flat=True))

        if tokens:
            multicast_message = messaging.MulticastMessage(
                notification=messaging.Notification(title=title, body=message),
                android=messaging.AndroidConfig(priority='high'),
                tokens=tokens
            )

            try:
                response = messaging.send_each_for_multicast(multicast_message)
                if response.failure_count > 0:
                    invalid_tokens = [
                        tokens[idx]
                        for idx, resp in enumerate(response.responses)
                        if not resp.success
                    ]

                    if invalid_tokens:
                        DeviceToken.objects.filter(token__in=invalid_tokens).delete()
            except Exception as e:
                print(e)

