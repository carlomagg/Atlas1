from rest_framework import serializers
from .models import Invoice, InvoiceItem, InvoiceDocument, Statement, SubscriptionPackage, Subscription
from accounts.serializers import UserSerializer


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ['id', 'product_name', 'quantity', 'rate', 'total']
        read_only_fields = ['total']


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True)
    company_details = UserSerializer(source='company', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id', 'company', 'company_details', 'atlas_wd_id', 'reference_number',
            'created_by', 'created_by_details', 'recipient', 'recipient_details',
            'status', 'created_at', 'updated_at', 'transaction_date',
            'payment_mode', 'total_amount', 'additional_charges', 'final_total',
            'driver_name', 'driver_contact', 'vehicle_number',
            'supporting_document', 'notes', 'rejection_reason', 'items'
        ]
        read_only_fields = ['created_at', 'updated_at', 'atlas_wd_id', 'status']

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        invoice = Invoice.objects.create(**validated_data)
        
        for item_data in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item_data)
        
        # Calculate and update totals
        total_amount = sum(item.total for item in invoice.items.all())
        invoice.total_amount = total_amount
        invoice.final_total = total_amount + invoice.additional_charges
        invoice.save()
        
        return invoice

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        
        # Update invoice fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        
        if items_data is not None:
            # Remove existing items
            instance.items.all().delete()
            
            # Create new items
            for item_data in items_data:
                InvoiceItem.objects.create(invoice=instance, **item_data)
            
            # Recalculate totals
            total_amount = sum(item.total for item in instance.items.all())
            instance.total_amount = total_amount
            instance.final_total = total_amount + instance.additional_charges
        
        instance.save()
        return instance


class InvoiceDocumentSerializer(serializers.ModelSerializer):
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)

    class Meta:
        model = InvoiceDocument
        fields = [
            'id', 'created_by', 'created_by_details',
            'recipient', 'recipient_details', 'invoice_file',
            'status', 'notes', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at', 'created_by']

    def create(self, validated_data):
        # Set the creator automatically
        validated_data['created_by'] = self.context['request'].user
        return super().create(validated_data)


class StatementSerializer(serializers.ModelSerializer):
    company_details = UserSerializer(source='company', read_only=True)
    created_by_details = UserSerializer(source='created_by', read_only=True)
    recipient_details = UserSerializer(source='recipient', read_only=True)

    class Meta:
        model = Statement
        fields = [
            'id', 'company', 'company_details', 'atlas_wd_id', 'reference_number',
            'start_date', 'end_date', 'created_by', 'created_by_details',
            'recipient', 'recipient_details', 'created_at', 'updated_at',
            'total_amount', 'transaction_count', 'statement_file'
        ]
        read_only_fields = ['created_at', 'updated_at', 'atlas_wd_id', 'created_by', 'total_amount', 'transaction_count']


class SubscriptionPackageSerializer(serializers.ModelSerializer):
    duration_days = serializers.IntegerField(
        min_value=1,
        help_text="Duration of subscription in days (e.g., 30 for monthly, 365 for yearly)"
    )

    class Meta:
        model = SubscriptionPackage
        fields = ['id', 'name', 'description', 'price', 'features', 'duration_days', 'is_active']

    def validate_duration_days(self, value):
        if value <= 0:
            raise serializers.ValidationError("Duration must be at least 1 day")
        return value


class SubscriptionSerializer(serializers.ModelSerializer):
    package_name = serializers.CharField(source='package.name', read_only=True)
    days_remaining = serializers.IntegerField(read_only=True)
    end_date = serializers.DateTimeField(read_only=True)

    class Meta:
        model = Subscription
        fields = [
            'id', 'package', 'package_name', 'status', 
            'start_date', 'end_date', 'amount_paid',
            'payment_reference', 'days_remaining'
        ]
        read_only_fields = ['user', 'status', 'start_date', 'end_date']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['days_remaining'] = instance.days_remaining()
        return data

    def create(self, validated_data):
        # Set amount_paid from package price
        validated_data['amount_paid'] = validated_data['package'].price
        return super().create(validated_data) 