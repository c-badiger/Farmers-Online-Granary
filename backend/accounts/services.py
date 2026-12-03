import hashlib
import hmac
import secrets
import time

from django.conf import settings
from django.core.cache import cache

from .models import UserProfile

OTP_TTL_SECONDS = 300  # 5 minutes
OTP_RATE_WINDOW_SECONDS = 600  # 10 minutes
OTP_MAX_REQUESTS = 3
OTP_COOLDOWN_SECONDS = 60
OTP_MAX_ATTEMPTS = 5
VERIFICATION_TTL_SECONDS = 300  # 5 minutes


class OTPRateLimitError(Exception):
    """Raised when OTP request rate limit or resend cooldown is exceeded."""


class OTPVerificationError(Exception):
    """Raised when OTP verification or reset verification fails."""


def normalize_mobile(mobile: str) -> str:
    """Trim whitespace consistently with UserProfile.mobile storage."""
    return (mobile or "").strip()


def _hash_secret(mobile: str, value: str) -> str:
    """Create a keyed HMAC-SHA256 digest bound to SECRET_KEY and mobile."""
    key = settings.SECRET_KEY.encode("utf-8")
    message = f"{mobile}:{value}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _otp_key(mobile: str) -> str:
    return f"pwd_reset:otp:{mobile}"


def _rate_key(mobile: str) -> str:
    return f"pwd_reset:rate:{mobile}"


def _cooldown_key(mobile: str) -> str:
    return f"pwd_reset:cooldown:{mobile}"


def _verify_key(mobile: str) -> str:
    return f"pwd_reset:verify:{mobile}"


def send_otp_sms(mobile: str, otp: str) -> None:
    """
    Dispatch OTP via SMS.

    In local development, logs the OTP to the Django backend terminal.
    In production, replace or extend this with an SMS gateway provider.
    """
    sms_backend = getattr(settings, "SMS_BACKEND", "console")

    if sms_backend == "console" or settings.DEBUG:
        print(
            f"[DEV SMS] Farmer's Online Granary password reset OTP for {mobile}: {otp} "
            f"(expires in {OTP_TTL_SECONDS // 60} minutes)"
        )
        return

    raise NotImplementedError("Production SMS backend is not configured.")


def request_password_reset_otp(mobile: str) -> None:
    """
    Enforce cooldown & rate limits, then generate and store a hashed 6-digit OTP
    if the mobile number is registered. Behavior and timing are kept consistent
    for unregistered numbers to prevent account enumeration.
    """
    normalized = normalize_mobile(mobile)
    now = time.time()

    cooldown_until = cache.get(_cooldown_key(normalized))
    if cooldown_until and now < cooldown_until:
        remaining = int(cooldown_until - now) + 1
        raise OTPRateLimitError(
            f"Please wait {remaining} seconds before requesting another OTP."
        )

    rate_data = cache.get(_rate_key(normalized))
    if rate_data is None:
        rate_data = {"count": 0, "window_start": now}

    if now - rate_data["window_start"] >= OTP_RATE_WINDOW_SECONDS:
        rate_data = {"count": 0, "window_start": now}

    if rate_data["count"] >= OTP_MAX_REQUESTS:
        raise OTPRateLimitError(
            "Maximum OTP requests reached. Please try again after 10 minutes."
        )

    rate_data["count"] += 1
    elapsed = int(now - rate_data["window_start"])
    remaining_window = max(1, OTP_RATE_WINDOW_SECONDS - elapsed)
    cache.set(_rate_key(normalized), rate_data, timeout=remaining_window)
    cache.set(
        _cooldown_key(normalized),
        now + OTP_COOLDOWN_SECONDS,
        timeout=OTP_COOLDOWN_SECONDS,
    )

    profile = (
        UserProfile.objects.filter(mobile=normalized)
        .select_related("user")
        .first()
    )

    if not profile:
        return

    # Invalidate any previous OTP or verification session when issuing a new OTP
    cache.delete(_otp_key(normalized))
    cache.delete(_verify_key(normalized))

    otp = f"{secrets.randbelow(1_000_000):06d}"
    cache.set(
        _otp_key(normalized),
        {
            "otp_hash": _hash_secret(normalized, otp),
            "user_id": profile.user_id,
            "attempts": 0,
            "expires_at": now + OTP_TTL_SECONDS,
        },
        timeout=OTP_TTL_SECONDS,
    )

    send_otp_sms(normalized, otp)


def verify_password_reset_otp(mobile: str, otp: str) -> str:
    """
    Verify the 6-digit OTP against its stored hash, enforce attempt limits and
    expiry, invalidate the OTP on success or lockout, and return a single-use
    opaque verification ID valid for 5 minutes.
    """
    normalized = normalize_mobile(mobile)
    record = cache.get(_otp_key(normalized))
    now = time.time()

    if not record or now > record["expires_at"]:
        cache.delete(_otp_key(normalized))
        raise OTPVerificationError("Invalid or expired OTP.")

    if record["attempts"] >= OTP_MAX_ATTEMPTS:
        cache.delete(_otp_key(normalized))
        raise OTPVerificationError(
            "Maximum OTP verification attempts exceeded. Please request a new OTP."
        )

    candidate_hash = _hash_secret(normalized, (otp or "").strip())
    if not hmac.compare_digest(record["otp_hash"], candidate_hash):
        attempts = record["attempts"] + 1
        if attempts >= OTP_MAX_ATTEMPTS:
            cache.delete(_otp_key(normalized))
            raise OTPVerificationError(
                "Maximum OTP verification attempts exceeded. Please request a new OTP."
            )

        remaining_ttl = max(1, int(record["expires_at"] - now))
        record["attempts"] = attempts
        cache.set(_otp_key(normalized), record, timeout=remaining_ttl)
        raise OTPVerificationError("Invalid or expired OTP.")

    # Consume OTP immediately so it cannot be reused
    cache.delete(_otp_key(normalized))

    verification_id = secrets.token_urlsafe(32)
    cache.set(
        _verify_key(normalized),
        {
            "verification_hash": _hash_secret(normalized, verification_id),
            "user_id": record["user_id"],
            "expires_at": now + VERIFICATION_TTL_SECONDS,
        },
        timeout=VERIFICATION_TTL_SECONDS,
    )
    return verification_id


def get_verified_reset_user_id(mobile: str, verification_id: str) -> int:
    """Validate the opaque verification ID for the given mobile and return user_id."""
    normalized = normalize_mobile(mobile)
    record = cache.get(_verify_key(normalized))
    now = time.time()

    if not record or now > record["expires_at"]:
        cache.delete(_verify_key(normalized))
        raise OTPVerificationError(
            "Verification session is invalid or has expired. Please request a new OTP."
        )

    candidate_hash = _hash_secret(normalized, (verification_id or "").strip())
    if not hmac.compare_digest(record["verification_hash"], candidate_hash):
        raise OTPVerificationError(
            "Verification session is invalid or has expired. Please request a new OTP."
        )

    return record["user_id"]


def clear_password_reset_state(mobile: str) -> None:
    """Remove all OTP and verification cache entries for a mobile number."""
    normalized = normalize_mobile(mobile)
    cache.delete(_otp_key(normalized))
    cache.delete(_verify_key(normalized))
    cache.delete(_cooldown_key(normalized))
