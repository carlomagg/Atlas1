"""
URL configuration for atlasbackend project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from rest_framework import permissions
from django.shortcuts import redirect
from django.http import HttpResponseRedirect
from admin_portal.views import upload_rich_text_image

# Customize the admin site - only changing the title
admin.site.site_header = "Atlas Admin"
admin.site.site_title = "Atlas Admin"
admin.site.index_title = "Welcome to Atlas Admin"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/accounts/', include('accounts.urls')),
    path('api/admin-portal/', include('admin_portal.urls')),
    path('api/products/', include('products.urls')),
    path('api/locations/', include('locations.urls')),
    path('api/messages/', include('messaging.urls')),
    path('api/transactions/', include('transactions.urls')),
    path('api/companies/', include('companies.urls')),
    path('api/services/', include('services.urls')),
    path('api/chat/', include('chat_support.urls')),
    # Public Quick Guide endpoints (outside admin-portal to avoid auth middleware)
    path('api/quick-guides/', include('admin_portal.public_urls')),
    # Rich text image upload endpoint (global utility)
    path('api/upload/rich-text-image/', upload_rich_text_image, name='upload-rich-text-image'),
]

# Serve media files in development mode
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
