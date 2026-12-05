from rest_framework.permissions import BasePermission


class IsFarmer(BasePermission):
    message = "Only farmer accounts can perform this action."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        profile = getattr(request.user, "profile", None)
        return bool(profile and profile.role == "farmer")
