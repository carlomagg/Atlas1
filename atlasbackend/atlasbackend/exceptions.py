from rest_framework.views import exception_handler
from rest_framework.exceptions import APIException, ValidationError
from rest_framework import status
from rest_framework.response import Response
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework.exceptions import NotFound, PermissionDenied, AuthenticationFailed, NotAuthenticated
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from django.conf import settings

class CustomAPIException(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'A server error occurred.'
    default_code = 'error'

    def __init__(self, detail=None, code=None, status_code=None):
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail, code)

class AgentPermissionRequired(PermissionDenied):
    """Custom exception for agent-specific permission errors"""
    default_detail = (
        "🔒 Agent Access Required\n\n"
        "You must be an active agent to view and modify this section. "
        "If you're not an agent yet, please apply for agent status through your profile. "
        "If you're already an agent, please ensure your agent status is active."
    )
    default_code = 'agent_permission_required'

class AdminPermissionRequired(PermissionDenied):
    """Custom exception for admin-specific permission errors"""
    default_detail = (
        "🔐 Admin Access Required\n\n"
        "You must be an administrator to access this section. "
        "Please contact your system administrator if you believe you should have access."
    )
    default_code = 'admin_permission_required'

def _normalize_error_message(msg: str) -> str:
    """
    Provide clearer, user-friendly error messages for common DRF errors.
    """
    text = (msg or '').strip()
    # Common DRF messages -> friendlier wording
    if text == 'Not a valid string.' or text.lower() == 'not a valid string':
        return 'Must be text (string).'
    if text == 'This field may not be null.':
        return 'This field is required.'
    if text == 'This field may not be blank.':
        return 'This field cannot be blank.'
    if 'The submitted data was not a file' in text:
        return 'Attachment must be uploaded as a file using Content-Type: multipart/form-data.'
    return text

def _humanize_field(field: str) -> str:
    # Convert snake_case or dotted paths to human readable labels
    if not field:
        return 'This field'
    parts = field.replace('.', ' ').replace('_', ' ').split()
    if not parts:
        return 'This field'
    # Capitalize each word for better labels (e.g., Business Type)
    words = []
    for p in parts:
        if p.isupper():
            words.append(p)
        else:
            words.append(p[:1].upper() + p[1:])
    return ' '.join(words)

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
                    error_msg = _normalize_error_message(str(error))
                    # Humanize required messages
                    if error_code == 'required' or error_msg == 'This field is required.':
                        label = _humanize_field(normalized_field)
                        # Use friendlier verbs for common field types
                        if any(k in normalized_field for k in ('type', 'category', 'status', 'choice', 'option')):
                            error_msg = f"Please select {label}."
                        elif normalized_field in ('quantity', 'purchase_quantity', 'count', 'amount'):
                            error_msg = f"Please enter {label}."
                        else:
                            error_msg = f"Please provide {label}."
                    # Humanize common invalid messages per field
                    if error_code == 'invalid' and error_msg == 'Must be text (string).' and normalized_field in ('body', 'attachment_name'):
                        error_msg = f"Please enter {_humanize_field(normalized_field)}."
                    if normalized_field == 'attachment' and 'Attachment must be uploaded as a file' in error_msg:
                        error_msg = 'Please upload a file for Attachment.'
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
                    "message": _normalize_error_message(str(error_detail))
                })
    elif isinstance(data, list):
        # Handle non-field errors
        for error in data:
            errors.append({
                "field": "non_field",
                "code": getattr(error, 'code', 'error'),
                "message": _normalize_error_message(str(error))
            })
    else:
        # Handle string errors
        errors.append({
            "field": "non_field",
            "code": "error",
            "message": _normalize_error_message(str(data))
        })
    
    return errors

def _build_error_response(errors, status_code, default_message=None, reauthenticate=False):
    """
    Create a client-friendly error response:
    - Top-level "message" is always present for easy UI display
    - "errors" list is only included in DEBUG or when EXPOSE_ERROR_DETAILS=True
    - Optional "reauthenticate" flag for auth-related errors
    """
    # Choose a friendly top-level message
    top_message = default_message or (errors[0]["message"] if errors else "An error occurred")

    payload = {
        "success": False,
        "message": top_message,
    }

    if reauthenticate:
        payload["reauthenticate"] = True

    expose_details = getattr(settings, "EXPOSE_ERROR_DETAILS", settings.DEBUG)
    if expose_details:
        payload["errors"] = errors

    return Response(payload, status=status_code)

def custom_exception_handler(exc, context):
    """
    Custom exception handler for consistent error responses
    """
    if isinstance(exc, Http404):
        exc = NotFound()
    elif isinstance(exc, PermissionDenied):
        # Provide a friendlier message for permission errors
        request = context.get('request')
        path = getattr(request, 'path', '') if request else ''
        method = getattr(request, 'method', '') if request else ''

        # Determine action verb
        verb_map = {
            'POST': 'create',
            'PUT': 'update',
            'PATCH': 'update',
            'DELETE': 'delete',
            'GET': 'view',
        }
        action = verb_map.get(method, 'perform this action')

        # Determine resource context and provide appropriate message
        if '/api/auth/agents/' in path:
            # Agent-specific endpoints
            friendly_msg = (
                "🔒 Agent Access Required\n\n"
                "You must be an active agent to view and modify this section. "
                "If you're not an agent yet, please apply for agent status through your profile. "
                "If you're already an agent, please ensure your agent status is active."
            )
        elif '/api/chat-support/' in path or 'agents' in path or 'chat' in path:
            # Chat agent-specific endpoints
            friendly_msg = (
                "You must be an active agent to view and chat in rooms."
            )
        elif '/api/products/' in path and '/media/' in path:
            resource = 'product media'
            friendly_msg = (
                f"You do not have permission to {action} {resource}. "
                "You can only modify resources that belong to your account, or you must be an admin. "
                "Please ensure you're logged in as the product owner, and that the product ID matches the media you're modifying."
            )
        elif '/api/products/' in path and '/brochures/' in path:
            resource = 'product brochure'
            friendly_msg = (
                f"You do not have permission to {action} {resource}. "
                "You can only modify resources that belong to your account, or you must be an admin. "
                "Please ensure you're logged in as the product owner, and that the product ID matches the brochure you're modifying."
            )
        elif '/api/products/' in path:
            resource = 'product'
            friendly_msg = (
                f"You do not have permission to {action} {resource}. "
                "You can only modify products that belong to your account, or you must be an admin. "
                "Please ensure you're logged in as the product owner."
            )
        elif '/api/admin/' in path:
            friendly_msg = (
                "🔐 Admin Access Required\n\n"
                "You must be an administrator to access this section. "
                "Please contact your system administrator if you believe you should have access."
            )
        else:
            resource = 'this resource'
            friendly_msg = (
                f"You do not have permission to {action} {resource}. "
                "Please ensure you have the appropriate permissions to access this content."
            )

        return _build_error_response([
            {
                "field": "non_field",
                "code": "permission_denied",
                "message": friendly_msg,
            }
        ], status.HTTP_403_FORBIDDEN, default_message=friendly_msg)
    elif isinstance(exc, (InvalidToken, TokenError)):
        # JWT-specific invalid/expired token handling
        msg_text = str(getattr(exc, 'detail', exc))
        is_expired = 'expired' in msg_text.lower()
        msg = "Your session has expired. Please log in again." if is_expired else "Your authentication token is invalid. Please log in again."
        return _build_error_response([
            {
                "field": "non_field",
                "code": "token_expired" if is_expired else "token_not_valid",
                "message": msg,
            }
        ], status.HTTP_401_UNAUTHORIZED, default_message=msg, reauthenticate=True)
    elif isinstance(exc, AuthenticationFailed):
        # Standardize auth failures coming from JWTAuthentication
        msg_text = str(getattr(exc, 'detail', exc))
        if 'token' in msg_text.lower() or 'invalid' in msg_text.lower() or 'expired' in msg_text.lower():
            is_expired = 'expired' in msg_text.lower()
            msg = "Your session has expired. Please log in again." if is_expired else "Authentication failed. Please log in again."
            return _build_error_response([
                {
                    "field": "non_field",
                    "code": "token_expired" if is_expired else "authentication_failed",
                    "message": msg,
                }
            ], status.HTTP_401_UNAUTHORIZED, default_message=msg, reauthenticate=True)
        # Fallback to a generic auth failed response
        return _build_error_response([
            {
                "field": "non_field",
                "code": "authentication_failed",
                "message": "Authentication failed.",
            }
        ], status.HTTP_401_UNAUTHORIZED, default_message="Authentication failed.")
    elif isinstance(exc, NotAuthenticated):
        return _build_error_response([
            {
                "field": "non_field",
                "code": "not_authenticated",
                "message": "Authentication credentials were not provided.",
            }
        ], status.HTTP_401_UNAUTHORIZED, default_message="Authentication required.")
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

        return _build_error_response(errors, status_code, default_message=errors[0]["message"] if errors else "Invalid input.")
    elif isinstance(exc, IntegrityError):
        exc = CustomAPIException(detail="Database integrity error occurred", status_code=status.HTTP_400_BAD_REQUEST)

    # Call REST framework's default exception handler first
    response = exception_handler(exc, context)

    if response is None:
        return _build_error_response([
            {
                "field": "non_field",
                "code": "unexpected_error",
                "message": "An unexpected error occurred",
            }
        ], status.HTTP_500_INTERNAL_SERVER_ERROR, default_message="An unexpected error occurred")

    # Format the error response
    if isinstance(exc, ValidationError):
        # Handle validation errors specially
        formatted = format_validation_errors(response.data)
        return _build_error_response(
            formatted,
            response.status_code,
            default_message=(formatted[0]["message"] if formatted else "Invalid input. Please check the highlighted fields."),
        )
    else:
        # Handle other types of errors
        default_msg = str(response.data.get('detail', response.data))
        return _build_error_response([
            {
                "field": "non_field",
                "code": getattr(exc, 'default_code', 'error'),
                "message": default_msg,
            }
        ], response.status_code, default_message=default_msg)