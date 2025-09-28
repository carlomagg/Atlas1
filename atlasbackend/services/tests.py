from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status
from decimal import Decimal
from .models import ITService, MediaService, ServiceBooking

User = get_user_model()


class ServicesModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
    
    def test_it_service_creation(self):
        service = ITService.objects.create(
            title='Test IT Service',
            description='Test description',
            price=100.00
        )
        self.assertEqual(service.title, 'Test IT Service')
        self.assertTrue(service.has_price)
        self.assertTrue(service.is_active)
    
    def test_media_service_creation(self):
        service = MediaService.objects.create(
            title='Test Media Service',
            description='Test description'
        )
        self.assertEqual(service.title, 'Test Media Service')
        self.assertFalse(service.has_price)
        self.assertTrue(service.is_active)
    
    def test_service_booking_creation(self):
        service = ITService.objects.create(
            title='Test Service',
            description='Test description'
        )
        
        booking = ServiceBooking.objects.create(
            service_type='it',
            service_id=service.id,
            service_title=service.title,
            full_name='John Doe',
            email='john@example.com',
            message='I need this service'
        )
        
        self.assertEqual(booking.full_name, 'John Doe')
        self.assertEqual(booking.status, 'pending')
        self.assertEqual(booking.contact_info, 'john@example.com')


class ServicesAPITest(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email='test@example.com',
            password='testpass123'
        )
        
        self.it_service = ITService.objects.create(
            title='Web Development',
            description='Custom website development',
            price=1000.00
        )
        
        self.media_service = MediaService.objects.create(
            title='Video Production',
            description='Professional video production'
        )
    
    def test_get_it_services(self):
        response = self.client.get('/api/services/it-services/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['title'], 'Web Development')
    
    def test_get_media_services(self):
        response = self.client.get('/api/services/media-services/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['title'], 'Video Production')
    
    def test_book_service_guest_user(self):
        data = {
            'service_type': 'it',
            'service_id': self.it_service.id,
            'full_name': 'Jane Doe',
            'email': 'jane@example.com',
            'message': 'I need web development services'
        }
        
        response = self.client.post('/api/services/book/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        
        # Check booking was created
        booking = ServiceBooking.objects.get(id=response.data['booking_id'])
        self.assertEqual(booking.full_name, 'Jane Doe')
        self.assertEqual(booking.service_type, 'it')
    
    def test_book_service_authenticated_user(self):
        self.client.force_authenticate(user=self.user)
        
        data = {
            'service_type': 'media',
            'service_id': self.media_service.id,
            'full_name': 'John Doe',
            'atlas_id': 'ATLAS123',
            'message': 'I need video production services'
        }
        
        response = self.client.post('/api/services/book/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        # Check booking was created with user
        booking = ServiceBooking.objects.get(id=response.data['booking_id'])
        self.assertEqual(booking.user, self.user)
    
    def test_services_overview(self):
        response = self.client.get('/api/services/overview/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data['it_services']), 1)
        self.assertEqual(len(response.data['media_services']), 1)
        self.assertEqual(response.data['total_services'], 2)
    
    def test_wallet_payment_success(self):
        """Test successful payment via wallet"""
        # Create wallet with sufficient balance
        from transactions.models import UserWallet
        wallet = UserWallet.objects.create(
            user=self.user,
            available_balance=Decimal('2000.00')
        )
        
        self.client.force_authenticate(user=self.user)
        
        data = {
            'service_type': 'it',
            'service_id': self.it_service.id
        }
        
        response = self.client.post('/api/services/pay/', data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        
        # Check wallet was debited
        wallet.refresh_from_db()
        self.assertEqual(wallet.available_balance, Decimal('1000.00'))
        
        # Check booking was created
        booking = ServiceBooking.objects.get(id=response.data['booking_id'])
        self.assertTrue(booking.is_paid)
        self.assertEqual(booking.status, 'paid')
    
    def test_wallet_payment_insufficient_balance(self):
        """Test payment failure due to insufficient balance"""
        # Create wallet with insufficient balance
        from transactions.models import UserWallet
        wallet = UserWallet.objects.create(
            user=self.user,
            available_balance=Decimal('500.00')
        )
        
        self.client.force_authenticate(user=self.user)
        
        data = {
            'service_type': 'it',
            'service_id': self.it_service.id
        }
        
        response = self.client.post('/api/services/pay/', data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['success'])
        self.assertIn('Insufficient wallet balance', response.data['message'])
    
    def test_check_wallet_balance(self):
        """Test wallet balance check endpoint"""
        from transactions.models import UserWallet
        wallet = UserWallet.objects.create(
            user=self.user,
            available_balance=Decimal('1500.00')
        )
        
        self.client.force_authenticate(user=self.user)
        
        response = self.client.get('/api/services/wallet-balance/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['balance'], '1500.00')
        self.assertEqual(response.data['formatted_balance'], '₦1,500.00')
