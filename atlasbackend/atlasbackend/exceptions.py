from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException, ValidationError
from rest_framework import status
from rest_framework.response import Response
from django.core.exceptions import ValidationError as DjangoValidationError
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

def format_validation_errors(data):
    """
    Format validation errors into a consistent structure
    """
    errors = []
    
    if isinstance(data, dict):
        for field, error_detail in data.items():
            if isinstance(error_detail, (list, dict)):
                # Handle nested serializer errors
                if isinstance(error_detail, dict):
                    nested_errors = format_validation_errors(error_detail)
                    errors.extend([{**err, "field": f"{field}.{err['field']}"} for err in nested_errors])
                else:
                    # Handle list of errors for a single field
                    for error in error_detail:
                        error_code = getattr(error, 'code', 'invalid')
                        error_msg = str(error)
                        errors.append({
                            "field": field,
                            "code": error_code,
                            "message": error_msg
                        })
    elif isinstance(data, list):
        # Handle non-field errors
        for error in data:
            errors.append({
                "field": "non_field",
                "code": getattr(error, 'code', 'error'),
                "message": str(error)
            })
    else:
        # Handle string errors
        errors.append({
            "field": "non_field",
            "code": "error",
            "message": str(data)
        })
    
    return errors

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
    elif isinstance(exc, DjangoValidationError):
        exc = ValidationError(detail=str(exc))
    elif isinstance(exc, IntegrityError):
        exc = CustomAPIException(detail="Database integrity error occurred", status_code=status.HTTP_400_BAD_REQUEST)

    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)

    if response is None:
        return Response({
            "errors": [{
                "field": "non_field",
                "code": "unexpected_error",
                "message": "An unexpected error occurred"
            }]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # Format the error response
    if isinstance(exc, ValidationError):
        # Handle validation errors specially
        return Response({
            "errors": format_validation_errors(response.data)
        }, status=response.status_code)
    else:
        # Handle other types of errors
        return Response({
            "errors": [{
                "field": "non_field",
                "code": getattr(exc, 'default_code', 'error'),
                "message": str(response.data.get('detail', response.data))
            }]
        }, status=response.status_code) 