from django.db.models.signals import post_save, pre_delete, post_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from .models import ProductImage, Product, ProductRequest, ProductRequestReply

@receiver(post_save, sender=ProductImage)
def set_primary_image(sender, instance, created, **kwargs):
    """
    Ensure at least one image is marked as primary if any images exist
    """
    if created and instance.is_primary:
        # If this image is being created and is marked as primary,
        # make all other images non-primary
        ProductImage.objects.filter(
            product=instance.product
        ).exclude(
            id=instance.id
        ).update(is_primary=False)
    elif created and ProductImage.objects.filter(product=instance.product).count() == 1:
        # If this is the first image, mark it as primary
        instance.is_primary = True
        instance.save(update_fields=['is_primary'])
    elif not ProductImage.objects.filter(product=instance.product, is_primary=True).exists():
        # If no images are marked as primary, mark the first one
        first_image = ProductImage.objects.filter(product=instance.product).first()
        if first_image:
            first_image.is_primary = True
            first_image.save(update_fields=['is_primary'])

@receiver(pre_delete, sender=ProductImage)
def handle_primary_image_deletion(sender, instance, **kwargs):
    """
    If the primary image is deleted, mark another one as primary
    """
    if instance.is_primary:
        # Get another image for this product
        other_image = ProductImage.objects.filter(
            product=instance.product
        ).exclude(
            id=instance.id
        ).first()
        
        if other_image:
            other_image.is_primary = True
            other_image.save(update_fields=['is_primary'])

# --- File cleanup for ProductRequest and ProductRequestReply ---

@receiver(post_delete, sender=ProductRequest)
def delete_product_request_file(sender, instance, **kwargs):
    """
    Ensure the ProductRequest.attachment file is removed from storage when the
    ProductRequest instance is deleted.
    """
    if instance.attachment:
        try:
            instance.attachment.delete(save=False)
        except Exception:
            # Fail silently to avoid breaking deletion flows
            pass


@receiver(pre_save, sender=ProductRequest)
def cleanup_replaced_product_request_file(sender, instance, **kwargs):
    """
    If the attachment is being replaced, delete the old file from storage.
    """
    if not instance.pk:
        return
    try:
        old = ProductRequest.objects.get(pk=instance.pk)
    except ProductRequest.DoesNotExist:
        return
    old_file = getattr(old, 'attachment', None)
    new_file = getattr(instance, 'attachment', None)
    if old_file and old_file != new_file:
        try:
            old_file.delete(save=False)
        except Exception:
            pass


# --- Admin email notification for new/pendings products ---

def _get_admin_emails():
    """Collect unique admin/staff emails."""
    try:
        User = get_user_model()
        emails = (
            User.objects.filter(
                Q(is_staff=True) | Q(is_superuser=True) | Q(is_admin=True)
            )
            .exclude(email__isnull=True)
            .exclude(email="")
            .values_list("email", flat=True)
            .distinct()
        )
        return list(emails)
    except Exception:
        return []


def _send_product_pending_admin_email(product: Product):
    recipients = _get_admin_emails()
    if not recipients:
        return

    subject = "New product pending approval"
    message = (
        f"A new product is pending approval.\n\n"
        f"Title: {product.title}\n"
        f"Seller: {getattr(product.seller, 'email', '')}\n"
        f"Product ID: {product.id}\n"
        f"Status: {product.status}\n\n"
        f"Please review and take action in the admin portal."
    )
    try:
        send_mail(
            subject=subject,
            message=message,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=recipients,
            fail_silently=True,
        )
    except Exception:
        # Never block product flow on email errors
        pass


@receiver(pre_save, sender=Product)
def detect_status_change_to_pending(sender, instance: Product, **kwargs):
    """
    Mark instance for notification if status transitions to PENDING.
    """
    if not instance.pk:
        return
    try:
        old = Product.objects.get(pk=instance.pk)
    except Product.DoesNotExist:
        return

    if old.status != "PENDING" and instance.status == "PENDING":
        # flag for post_save to send email after successful save
        setattr(instance, "_notify_pending", True)


@receiver(post_save, sender=Product)
def notify_admins_on_new_or_pending_product(sender, instance: Product, created, **kwargs):
    """
    Send admin email when:
    - A new product is created with status PENDING
    - An existing product's status changes to PENDING
    """
    should_notify = False
    if created and instance.status == "PENDING":
        should_notify = True
    elif getattr(instance, "_notify_pending", False):
        should_notify = True

    if should_notify:
        _send_product_pending_admin_email(instance)
        # cleanup flag if present
        if hasattr(instance, "_notify_pending"):
            delattr(instance, "_notify_pending")


@receiver(post_delete, sender=ProductRequestReply)
def delete_product_request_reply_file(sender, instance, **kwargs):
    """
    Remove ProductRequestReply.attachment from storage when the reply is deleted
    (including cascading deletes when the parent ProductRequest is deleted).
    """
    if instance.attachment:
        try:
            instance.attachment.delete(save=False)
        except Exception:
            pass


@receiver(pre_save, sender=ProductRequestReply)
def cleanup_replaced_product_request_reply_file(sender, instance, **kwargs):
    """
    If the reply attachment is being replaced, delete the previous file.
    """
    if not instance.pk:
        return
    try:
        old = ProductRequestReply.objects.get(pk=instance.pk)
    except ProductRequestReply.DoesNotExist:
        return
    old_file = getattr(old, 'attachment', None)
    new_file = getattr(instance, 'attachment', None)
    if old_file and old_file != new_file:
        try:
            old_file.delete(save=False)
        except Exception:
            pass