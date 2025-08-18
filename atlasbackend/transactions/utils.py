from django.utils import timezone
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
from datetime import timedelta
from .models import Subscription


def get_active_subscription(user):
    """
    Get user's active subscription if any
    """
    return Subscription.objects.filter(
        user=user,
        status='ACTIVE',
        start_date__lte=timezone.now(),
        end_date__gt=timezone.now()
    ).first()


def check_feature_access(user, feature_key):
    """
    Check if user has access to a specific feature through their active subscription
    Returns (has_access, feature_value)
    """
    subscription = get_active_subscription(user)
    if not subscription:
        return False, None
    
    # Features are defined on the SubscriptionPackage, not Subscription
    package = subscription.package if subscription else None
    if not package:
        return False, None

    return (
        package.has_feature(feature_key),
        package.get_feature_value(feature_key)
    )


def has_feature_access(user, feature_key):
    """
    Quick check if user has access to a feature
    """
    has_access, _ = check_feature_access(user, feature_key)
    return has_access


def get_feature_value(user, feature_key):
    """
    Get feature value for user if they have access
    """
    _, value = check_feature_access(user, feature_key)
    return value


def send_subscription_confirmation_email(subscription):
    """Send confirmation email when user subscribes"""
    subject = f'Welcome to {subscription.package.name} Package!'
    context = {
        'user': subscription.user,
        'package': subscription.package,
        'start_date': subscription.start_date.strftime('%Y-%m-%d'),
        'end_date': subscription.end_date.strftime('%Y-%m-%d'),
        'features': subscription.package.features
    }
    
    html_message = render_to_string('subscription/email/welcome.html', context)
    plain_message = f"""
    Thank you for subscribing to {subscription.package.name} Package!
    
    Your subscription details:
    - Start Date: {subscription.start_date.strftime('%Y-%m-%d')}
    - End Date: {subscription.end_date.strftime('%Y-%m-%d')}
    - Amount Paid: ₦{subscription.amount_paid}
    
    You now have access to all {subscription.package.name} features.
    """
    
    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[subscription.user.email],
        fail_silently=False,
    )


def send_subscription_expiry_reminder(subscription):
    """Send reminder email when subscription is about to expire"""
    subject = f'Your {subscription.package.name} Package Subscription is Ending Soon'
    context = {
        'user': subscription.user,
        'package': subscription.package,
        'end_date': subscription.end_date.strftime('%Y-%m-%d'),
        'renewal_url': f"{settings.SITE_URL}/subscription/pricing/"
    }
    
    html_message = render_to_string('subscription/email/expiry_reminder.html', context)
    plain_message = f"""
    Your {subscription.package.name} Package subscription is ending on {subscription.end_date.strftime('%Y-%m-%d')}.
    
    To avoid any interruption in service, please renew your subscription.
    Visit {settings.SITE_URL}/subscription/pricing/ to renew.
    """
    
    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[subscription.user.email],
        fail_silently=False,
    )


def send_subscription_expired_email(subscription):
    """Send email when subscription expires"""
    subject = f'Your {subscription.package.name} Package Subscription has Expired'
    context = {
        'user': subscription.user,
        'package': subscription.package,
        'renewal_url': f"{settings.SITE_URL}/subscription/pricing/"
    }
    
    html_message = render_to_string('subscription/email/expired.html', context)
    plain_message = f"""
    Your {subscription.package.name} Package subscription has expired.
    
    To continue using our services, please renew your subscription.
    Visit {settings.SITE_URL}/subscription/pricing/ to renew.
    """
    
    send_mail(
        subject=subject,
        message=plain_message,
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[subscription.user.email],
        fail_silently=False,
    )


def check_expiring_subscriptions():
    """Check for subscriptions that are about to expire and send reminders"""
    # Get subscriptions expiring in 7 days
    seven_days_from_now = timezone.now() + timedelta(days=7)
    expiring_soon = Subscription.objects.filter(
        status='ACTIVE',
        end_date__date=seven_days_from_now.date()
    )
    
    # Get subscriptions expiring in 3 days
    three_days_from_now = timezone.now() + timedelta(days=3)
    expiring_very_soon = Subscription.objects.filter(
        status='ACTIVE',
        end_date__date=three_days_from_now.date()
    )
    
    # Get subscriptions expiring in 1 day
    tomorrow = timezone.now() + timedelta(days=1)
    expiring_tomorrow = Subscription.objects.filter(
        status='ACTIVE',
        end_date__date=tomorrow.date()
    )
    
    # Send reminders
    for subscription in expiring_soon:
        send_subscription_expiry_reminder(subscription)
    
    for subscription in expiring_very_soon:
        send_subscription_expiry_reminder(subscription)
    
    for subscription in expiring_tomorrow:
        send_subscription_expiry_reminder(subscription)


def check_expired_subscriptions():
    """Check for expired subscriptions and update their status"""
    now = timezone.now()
    expired_subscriptions = Subscription.objects.filter(
        status='ACTIVE',
        end_date__lt=now
    )
    
    for subscription in expired_subscriptions:
        subscription.status = 'EXPIRED'
        subscription.save()
        send_subscription_expired_email(subscription) 