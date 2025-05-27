from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.utils import timezone
from .models import ProductImage, Product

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