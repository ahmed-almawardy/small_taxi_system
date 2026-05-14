from rest_framework.exceptions import PermissionDenied, NotAuthenticated
from rest_framework.permissions import BasePermission

from core.authentication import is_jwt_blocked
from core.models import User


class CanResendOTPToken(BasePermission):
    def has_permission(self, request, view):
        return True  # could be changed in order to have the business logic


class CanVerifyOTPToken(BasePermission):
    def has_permission(self, request, view):
        return True  # could be changed in order to have the business logic


class UserClientCanLogin(BasePermission):
    def has_permission(self, request, view):
        return True  # could be changed in order to have the business logic


class JWTTokenIsExpired(NotAuthenticated):
    default_detail = "Token expired"


class UserIsNotActive(PermissionDenied):
    default_code = "user-not-active"
    default_detail = "current user is not active"


class JWTTokenNotExpired(BasePermission):
    """we're not verifying the user is authenticated or not that is a task for other permission,
    but we validate the passed token it is valid or not"""

    def has_permission(self, request, view):
        if request.auth and is_jwt_blocked(request.auth):
            raise JWTTokenIsExpired
        return True


class RequestUserActive(BasePermission):
    def has_permission(self, request, view):
        user: User = request.user
        if not user.is_active:
            raise UserIsNotActive
        return True


class ClientCanCreateTrip(BasePermission):
    def has_permission(self, request, view):
        return True
