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
            # Normalize common keys
            normalized_field = 'non_field' if field in ('non_field_errors', 'detail', 'non_field') else field
            if isinstance(error_detail, dict):
                # Handle nested serializer errors
                nested_errors = format_validation_errors(error_detail)
                errors.extend([{**err, "field": f"{normalized_field}.{err['field']}"} for err in nested_errors])
            elif isinstance(error_detail, list):
                # Handle list of errors for a single field
                for error in error_detail:
                    error_code = getattr(error, 'code', 'invalid')
                    error_msg = str(error)
                    errors.append({
                        "field": normalized_field,
                        "code": error_code,
                        "message": error_msg
                    })
            else:
                # Single string or value
                errors.append({
                    "field": normalized_field,
                    "code": 'invalid',
                    "message": str(error_detail)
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
        # Handle Django ValidationError directly to preserve codes
        errors = []
        status_code = status.HTTP_400_BAD_REQUEST

        error_dict = getattr(exc, 'error_dict', None)
        error_list = getattr(exc, 'error_list', None)

        if error_dict:
            for field, field_errors in error_dict.items():
                normalized_field = 'non_field' if field in ('non_field_errors', 'detail', 'non_field') else field
                for err in field_errors:
                    code = getattr(err, 'code', 'invalid')
                    msg_list = getattr(err, 'messages', [str(err)])
                    for msg in msg_list:
                        errors.append({
                            'field': normalized_field,
                            'code': code,
                            'message': msg,
                        })
        elif error_list:
            for err in error_list:
                code = getattr(err, 'code', 'invalid')
                msg_list = getattr(err, 'messages', [str(err)])
                for msg in msg_list:
                    errors.append({
                        'field': 'non_field',
                        'code': code,
                        'message': msg,
                    })
        else:
            # Fallback
            errors.append({
                'field': 'non_field',
                'code': 'invalid',
                'message': str(exc),
            })

        # Optional: upgrade certain application-level conflicts to 409
        if any(e.get('code') in ('already_approved', 'already_pending') for e in errors):
            status_code = status.HTTP_409_CONFLICT

        return Response({'errors': errors}, status=status_code)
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