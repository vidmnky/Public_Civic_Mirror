"""
Congress API Client — CWC (House) and SCWC (Senate) message dispatch.

Handles the actual API calls to deliver constituent messages.
The guardrail validation in cwc_guardrails.py runs BEFORE this module is called.

SCWC endpoint details come from the SOAPBox portal (soapbox.senate.gov).
CWC endpoint details come after vendor approval (cwc.vendors@mail.house.gov).
Both use the CongressContact singleton for credentials.
"""
import json
import logging
import urllib.request
import urllib.parse
from django.utils import timezone

logger = logging.getLogger(__name__)


def submit_message(congress_message):
    """
    Submit a CongressMessage to the appropriate API (CWC or SCWC).

    This is the ONLY function that actually sends data to Congress.
    It is called AFTER all guardrail checks have passed.

    Returns (success: bool, response_text: str).
    """
    from .models import CongressContact
    config = CongressContact.get()

    if congress_message.chamber == 'senate':
        return _submit_scwc(congress_message, config)
    elif congress_message.chamber == 'house':
        return _submit_cwc(congress_message, config)
    else:
        congress_message.status = 'failed'
        congress_message.error_message = f'Unknown chamber: {congress_message.chamber}'
        congress_message.save()
        return False, congress_message.error_message


def _submit_scwc(msg, config):
    """
    Submit to Senate SOAPBox (SCWC) API.

    TODO: Wire in actual endpoint URL and auth from soapbox.senate.gov docs.
    The CongressContact.scwc_vendor_id holds the Delivery Agent ID.

    Expected message format (based on SCWC documentation):
    - Delivery agent credentials (vendor ID)
    - Campaign ID
    - Recipient (senator bioguide ID or office)
    - Sender info (name, email, address, city, state, zip, phone)
    - Message (subject, body, topic)
    """
    if not config.scwc_vendor_id:
        msg.status = 'failed'
        msg.error_message = 'SCWC vendor ID not configured. Set it in king admin.'
        msg.save()
        return False, msg.error_message

    # Build the message payload
    payload = _build_payload(msg, config.scwc_vendor_id)

    # TODO: Replace with actual SCWC endpoint once API docs are available
    # The endpoint URL and auth header format come from the SOAPBox portal.
    #
    # When ready, uncomment and update:
    # endpoint = 'https://soapbox.senate.gov/api/v1/messages'  # placeholder
    # headers = {
    #     'Content-Type': 'application/json',
    #     'Authorization': f'Bearer {config.scwc_vendor_id}',
    # }
    # return _send_request(msg, endpoint, payload, headers)

    # For now: mark as confirmed and log. No actual API call.
    msg.status = 'confirmed'
    msg.vendor_id = config.scwc_vendor_id
    msg.api_response = json.dumps({
        'note': 'SCWC endpoint not yet wired. Message validated and queued.',
        'payload': payload,
    })
    msg.save()
    logger.info('SCWC message queued (endpoint not yet wired): %s → %s',
                msg.sender_name, msg.official_name)
    return True, 'Message validated and queued. SCWC endpoint integration pending.'


def _submit_cwc(msg, config):
    """
    Submit to House CWC API.

    TODO: Wire in actual endpoint URL and auth after vendor approval.
    The CongressContact.cwc_vendor_id holds the Vendor Identification Number.
    """
    if not config.cwc_vendor_id:
        msg.status = 'failed'
        msg.error_message = 'CWC vendor ID not configured. Awaiting vendor approval.'
        msg.save()
        return False, msg.error_message

    payload = _build_payload(msg, config.cwc_vendor_id)

    # TODO: Replace with actual CWC endpoint after vendor approval.
    msg.status = 'confirmed'
    msg.vendor_id = config.cwc_vendor_id
    msg.api_response = json.dumps({
        'note': 'CWC endpoint not yet wired. Message validated and queued.',
        'payload': payload,
    })
    msg.save()
    logger.info('CWC message queued (endpoint not yet wired): %s → %s',
                msg.sender_name, msg.official_name)
    return True, 'Message validated and queued. CWC endpoint integration pending.'


def _build_payload(msg, vendor_id):
    """Build the standardized message payload used by both CWC and SCWC."""
    # Parse address into components
    addr_parts = (msg.sender_address or '').strip().split(',')
    street = addr_parts[0].strip() if addr_parts else ''
    city = addr_parts[1].strip() if len(addr_parts) > 1 else ''

    return {
        'vendor_id': vendor_id,
        'campaign_id': msg.campaign_id or 'civic-mirror-general',
        'recipient': {
            'bioguide_id': _get_bioguide_id(msg.official) if msg.official else '',
            'name': msg.official_name,
            'chamber': msg.chamber,
        },
        'sender': {
            'first_name': msg.sender_name.split()[0] if msg.sender_name else '',
            'last_name': ' '.join(msg.sender_name.split()[1:]) if msg.sender_name else '',
            'email': msg.sender_email,
            'address': street,
            'city': city,
            'state': msg.sender_state,
            'zip': msg.sender_zip,
        },
        'message': {
            'subject': msg.subject,
            'body': msg.body,
            'topic': msg.topic or '',
        },
    }


def _get_bioguide_id(official):
    """Extract bioguide ID from an official record if available."""
    if not official:
        return ''
    # Check if bioguide_id is stored in the official's external IDs or verification_source
    vs = official.verification_source or ''
    if 'bioguide:' in vs:
        for part in vs.split(';'):
            if part.strip().startswith('bioguide:'):
                return part.strip().split(':', 1)[1]
    return ''


def _send_request(msg, endpoint, payload, headers):
    """
    Actually send the HTTP request to CWC/SCWC.
    Called only when endpoints are wired in.
    """
    try:
        req_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(endpoint, data=req_data, headers=headers, method='POST')
        with urllib.request.urlopen(req, timeout=30) as resp:
            response_text = resp.read().decode('utf-8')
            msg.status = 'sent'
            msg.sent_at = timezone.now()
            msg.api_response = response_text
            msg.save()
            logger.info('Message sent successfully: %s → %s', msg.sender_name, msg.official_name)
            return True, response_text
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        msg.status = 'failed'
        msg.error_message = f'HTTP {e.code}: {error_body[:500]}'
        msg.api_response = error_body
        msg.save()
        logger.error('Message send failed: %s → %s: %s', msg.sender_name, msg.official_name, msg.error_message)
        return False, msg.error_message
    except Exception as e:
        msg.status = 'failed'
        msg.error_message = str(e)[:500]
        msg.save()
        logger.error('Message send error: %s → %s: %s', msg.sender_name, msg.official_name, e)
        return False, msg.error_message
