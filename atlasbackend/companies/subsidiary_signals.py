from django.db.models.signals import post_save, pre_delete, post_delete, pre_save
from django.dispatch import receiver


@receiver(post_save, sender='products.Product')
def update_subsidiary_product_count_on_save(sender, instance, created, **kwargs):
    """
    Update subsidiary product count when a product is created or updated
    """
    if instance.subsidiary:
        try:
            instance.subsidiary.update_product_count()
        except Exception as e:
            print(f"Error updating subsidiary product count: {e}")


@receiver(post_delete, sender='products.Product')
def update_subsidiary_product_count_on_delete(sender, instance, **kwargs):
    """
    Update subsidiary product count when a product is deleted
    """
    if instance.subsidiary:
        try:
            instance.subsidiary.update_product_count()
        except Exception as e:
            print(f"Error updating subsidiary product count on delete: {e}")


@receiver(pre_save, sender='products.Product')
def handle_subsidiary_change(sender, instance, **kwargs):
    """
    Handle when a product is moved between subsidiaries
    """
    if instance.pk:
        try:
            old_product = sender.objects.get(pk=instance.pk)
            # Store old subsidiary for post_save signal
            instance._old_subsidiary = old_product.subsidiary
        except sender.DoesNotExist:
            instance._old_subsidiary = None
    else:
        instance._old_subsidiary = None


@receiver(post_save, sender='products.Product')
def update_old_subsidiary_count(sender, instance, created, **kwargs):
    """
    Update old subsidiary count when product is moved to different subsidiary
    """
    if not created and hasattr(instance, '_old_subsidiary'):
        old_subsidiary = instance._old_subsidiary
        if old_subsidiary and old_subsidiary != instance.subsidiary:
            try:
                old_subsidiary.update_product_count()
            except Exception as e:
                print(f"Error updating old subsidiary product count: {e}")
        # Clean up the temporary attribute
        if hasattr(instance, '_old_subsidiary'):
            delattr(instance, '_old_subsidiary')
