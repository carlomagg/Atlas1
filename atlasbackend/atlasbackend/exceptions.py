from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException
from rest_framework import status
from rest_framework.response import Response
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework.exceptions import NotFound, PermissionDenied, AuthenticationFailed

class CustomAPIException(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'A server error occurred.'
    default_code = 'error'

    def __init__(self, detail=None, code=None, status_code=None):
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail, code)

def custom_exception_handler(exc, context):
    """
    Custom exception handler for consistent error responses
    """
    if isinstance(exc, Http404):
        exc = NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = PermissionDenied()
    elif isinstance(exc, AuthenticationFailed):
        exc = AuthenticationFailed()
    elif isinstance(exc, ValidationError):
        exc = CustomAPIException(detail=str(exc), status_code=status.HTTP_400_BAD_REQUEST)
    elif isinstance(exc, IntegrityError):
        exc = CustomAPIException(detail="Database integrity error occurred", status_code=status.HTTP_400_BAD_REQUEST)

    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)

    if response is None:
        return Response({
            'status': 'error',
            'message': 'An unexpected error occurred',
            'code': 'unexpected_error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # Customize the error response format
    error_data = {
        'status': 'error',
        'message': response.data.get('detail', str(response.data)),
        'code': response.data.get('code', 'error')
    }

    # Add validation errors if they exist
    if isinstance(response.data, dict) and 'detail' not in response.data:
        error_data['errors'] = response.data

    return Response(error_data, status=response.status_code) 