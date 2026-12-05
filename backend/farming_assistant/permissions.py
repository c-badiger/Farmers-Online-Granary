from accounts.models import UserProfile
from rest_framework.permissions import BasePermission


class IsFarmer(BasePermission):
    message = "Only farmer accounts may use the farming assistant."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False

        try:
            return request.user.profile.role == "farmer"
        except UserProfile.DoesNotExist:
            return False
