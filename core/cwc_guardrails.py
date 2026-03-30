"""
CWC / SCWC Guardrails — Congressional Contact Compliance
=========================================================

Enforces requirements from:
- House CWC Usage Agreement (§6, §7)
- House CWC Level of Service Standards (Advocacy Vendors)
- Senate SCWC Terms of Service (§6)

Every function returns (ok: bool, reason: str).
If ok is False, the message MUST NOT be sent.
"""
import logging
import secrets
from datetime import timedelta
from django.utils import timezone
from django.core.validators import validate_email
from django.core.exceptions import ValidationError

logger = logging.getLogger(__name__)


def check_system_enabled(chamber):
    """
    CWC Agreement §5(a): Access may be withdrawn at will.
    CWC Standards §A.9: CAO can suspend operations.
    SCWC ToS: Senate may suspend operations.

    Returns (ok, reason). If the kill switch is off, message is blocked.
    """
    from .models import CongressContact
    config = CongressContact.get()

    if chamber == 'house' and not config.cwc_enabled:
        return False, 'House CWC API is currently disabled by admin.'
    if chamber == 'senate' and not config.scwc_enabled:
        return False, 'Senate SCWC API is currently disabled by admin.'
    if config.suspension_note:
        return False, f'System suspended: {config.suspension_note}'
    return True, ''


def check_user_authenticated(user):
    """
    CWC Agreement §7(a): Every message must be authorized by the email owner.
    Anonymous users cannot authorize anything.
    """
    if not user or not user.is_authenticated:
        return False, 'You must be signed in to contact Congress.'
    return True, ''


def check_email_verified(user):
    """
    CWC Agreement §7(b): No invalid or spam trap email addresses.
    SCWC ToS §6: No invalid or unusable email addresses.

    User must have a verified email on file.
    """
    from .models import CongressContact, EmailVerification
    config = CongressContact.get()
    if not config.require_email_verification:
        return True, ''

    try:
        ev = user.email_verification
        if not ev.verified:
            return False, 'Your email address must be verified before contacting Congress. Check your inbox for the verification link.'
        return True, ''
    except EmailVerification.DoesNotExist:
        return False, 'You must verify your email address before contacting Congress.'


def check_address_verified(user):
    """
    Congressional forms require constituent address for district validation.
    CWC validates that sender lives in the member's district.
    """
    from .models import CongressContact
    config = CongressContact.get()
    if not config.require_address_verification:
        return True, ''

    try:
        profile = user.profile
    except Exception:
        return False, 'You must complete your profile with your address before contacting Congress.'

    if not profile.address or not profile.state:
        return False, 'Your profile must include your address and state.'
    if not profile.address_verified:
        return False, 'Your address must be verified before contacting Congress.'
    return True, ''


def check_constituent_match(user, official):
    """
    Congressional contact forms validate constituency.
    CWC/SCWC will reject messages from non-constituents.
    We enforce this upfront to avoid wasting API calls and protect our vendor status.
    """
    from .models import CongressContact
    config = CongressContact.get()
    if not config.require_constituent_match:
        return True, ''

    if not official or not official.district:
        return True, ''  # Can't verify — allow but flag

    try:
        profile = user.profile
    except Exception:
        return False, 'Complete your profile to verify constituency.'

    off_state = (official.district.state or '').upper()
    user_state = (profile.state or '').upper()

    # For federal officials, state match is the minimum
    if off_state and user_state and off_state != user_state:
        return False, f'You can only contact officials who represent you. This official represents {off_state}, but your profile shows {user_state}.'

    return True, ''


def check_rate_limit(user):
    """
    Prevent flooding. Not explicitly in the agreement, but critical for
    maintaining good standing with CAO (Agreement §5b: CAO may terminate
    if not satisfied with performance).
    """
    from .models import CongressContact, CongressMessage
    config = CongressContact.get()

    now = timezone.now()

    # Hourly limit
    hour_ago = now - timedelta(hours=1)
    hourly_count = CongressMessage.objects.filter(
        user=user,
        created_at__gte=hour_ago,
        status__in=['confirmed', 'sent', 'delivered'],
    ).count()
    if hourly_count >= config.max_messages_per_user_per_hour:
        return False, f'You can send at most {config.max_messages_per_user_per_hour} messages per hour. Please wait before sending another.'

    # Daily limit
    day_ago = now - timedelta(hours=24)
    daily_count = CongressMessage.objects.filter(
        user=user,
        created_at__gte=day_ago,
        status__in=['confirmed', 'sent', 'delivered'],
    ).count()
    if daily_count >= config.max_messages_per_user_per_day:
        return False, f'You can send at most {config.max_messages_per_user_per_day} messages per day. Please try again tomorrow.'

    return True, ''


def check_message_content(subject, body):
    """
    CWC Agreement §7(a): Message must be authorized by the sender.
    This means no empty/placeholder content — the user must have actually
    written or meaningfully reviewed the message.
    """
    if not subject or not subject.strip():
        return False, 'Subject is required.'
    if not body or not body.strip():
        return False, 'Message body is required.'
    if len(body.strip()) < 20:
        return False, 'Message is too short. Please write a substantive message.'
    if len(body) > 10000:
        return False, 'Message is too long (max 10,000 characters).'
    if len(subject) > 500:
        return False, 'Subject is too long (max 500 characters).'
    return True, ''


def check_duplicate_message(user, official, body):
    """
    Prevent sending the same message to the same official twice.
    Protects against double-clicks and automated replay.
    """
    from .models import CongressMessage
    recent = timezone.now() - timedelta(hours=24)
    exists = CongressMessage.objects.filter(
        user=user,
        official=official,
        body=body,
        created_at__gte=recent,
        status__in=['confirmed', 'sent', 'delivered'],
    ).exists()
    if exists:
        return False, 'You already sent this exact message to this official in the last 24 hours.'
    return True, ''


def validate_all(user, official, subject, body, chamber):
    """
    Run ALL guardrail checks. Returns (ok, errors) where errors is a list
    of failure reasons. Message MUST NOT be sent if ok is False.
    """
    errors = []
    checks = [
        check_system_enabled(chamber),
        check_user_authenticated(user),
    ]

    # Only run user-dependent checks if authenticated
    if user and user.is_authenticated:
        checks.extend([
            check_email_verified(user),
            check_address_verified(user),
            check_constituent_match(user, official),
            check_rate_limit(user),
            check_duplicate_message(user, official, body),
        ])

    checks.append(check_message_content(subject, body))

    for ok, reason in checks:
        if not ok:
            errors.append(reason)

    if errors:
        logger.warning(
            'CWC guardrail blocked message: user=%s official=%s errors=%s',
            getattr(user, 'username', 'anon'),
            getattr(official, 'name', 'unknown'),
            errors,
        )

    return len(errors) == 0, errors


def generate_verification_token():
    """Generate a secure token for email verification."""
    return secrets.token_urlsafe(48)


def get_vendor_ids(chamber):
    """
    CWC Agreement §6: Every message must include Vendor ID + Campaign ID.
    SCWC ToS: Same requirement.
    """
    from .models import CongressContact
    config = CongressContact.get()
    if chamber == 'house':
        return config.cwc_vendor_id, ''
    elif chamber == 'senate':
        return config.scwc_vendor_id, ''
    return '', ''
