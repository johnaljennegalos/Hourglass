from .models import NotificationPreference, Notification
from django.core.mail import send_mail
from django.conf import settings


def send_notification(recipient, title, message, booking=None):
    pref, _ = NotificationPreference.objects.get_or_create(user=recipient)

    if pref.in_app_enabled:
        Notification.objects.create(recipient=recipient, booking=booking, title=title, message=message)

    if pref.email_enabled and recipient.email:
        send_mail(subject=title, message=message, from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[recipient.email], fail_silently=True)