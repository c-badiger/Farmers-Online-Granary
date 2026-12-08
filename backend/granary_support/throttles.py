from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class GranarySupportAnonymousThrottle(AnonRateThrottle):
    scope = "granary_support_anon"


class GranarySupportAuthenticatedThrottle(UserRateThrottle):
    scope = "granary_support_user"
