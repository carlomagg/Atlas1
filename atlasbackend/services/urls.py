from django.urls import path
from . import views

app_name = 'services'

urlpatterns = [
    # Public endpoints (accessible to all users including guests)
    path('overview/', views.services_overview, name='services-overview'),
    
    # IT Services
    path('it-services/', views.ITServiceListView.as_view(), name='it-services-list'),
    path('it-services/<int:pk>/', views.ITServiceDetailView.as_view(), name='it-service-detail'),
    
    # Media Services  
    path('media-services/', views.MediaServiceListView.as_view(), name='media-services-list'),
    path('media-services/<int:pk>/', views.MediaServiceDetailView.as_view(), name='media-service-detail'),
    
    # Booking endpoints
    path('book/', views.book_service, name='book-service'),
    
    # Payment endpoints (requires authentication)
    path('pay/', views.pay_for_service, name='pay-for-service'),
    path('wallet-balance/', views.check_wallet_balance, name='check-wallet-balance'),
    
    # User booking management (requires authentication)
    path('my-bookings/', views.UserBookingsListView.as_view(), name='user-bookings-list'),
    path('my-bookings/<int:pk>/', views.UserBookingDetailView.as_view(), name='user-booking-detail'),
    path('my-bookings-history/', views.UserBookingHistoryView.as_view(), name='user-bookings-history'),
    
    # Admin endpoints (requires admin privileges)
    path('admin/bookings/', views.AdminBookingsListView.as_view(), name='admin-bookings-list'),
    path('admin/bookings/<int:pk>/', views.AdminBookingDetailView.as_view(), name='admin-booking-detail'),
    path('admin/bookings/<int:booking_id>/respond/', views.admin_respond_to_booking, name='admin-respond-booking'),
    path('admin/dashboard-stats/', views.admin_dashboard_stats, name='admin-dashboard-stats'),
]
