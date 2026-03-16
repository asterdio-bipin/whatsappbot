"""
WhatsApp Cloud API helper functions.
Handles parsing incoming webhook messages and sending replies.
"""

import httpx
import os
import logging
import hashlib
import hmac

logger = logging.getLogger(__name__)

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET")
WHATSAPP_API_URL = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"


def verify_webhook_signature(raw_body: bytes, signature_header: str | None) -> bool:
    """
    Validate X-Hub-Signature-256 header sent by Meta.

    Header format: sha256=<hex_digest>
    Digest algorithm: HMAC-SHA256(app_secret, raw_body)
    """
    if not WHATSAPP_APP_SECRET:
        logger.error("WHATSAPP_APP_SECRET is not configured")
        return False

    if not signature_header:
        logger.warning("Missing X-Hub-Signature-256 header")
        return False

    expected_hash = hmac.new(
        WHATSAPP_APP_SECRET.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()
    expected_signature = f"sha256={expected_hash}"

    if not hmac.compare_digest(expected_signature, signature_header):
        logger.warning("Invalid X-Hub-Signature-256")
        return False

    return True


def parse_message(body: dict) -> tuple[str, str] | None:
    """
    Parse incoming webhook payload from Meta.
    Returns (phone_number, message_text) or None if not a valid text message.
    """
    try:
        entry = body.get("entry", [{}])[0]
        changes = entry.get("changes", [{}])[0]
        value = changes.get("value", {})
        messages = value.get("messages", [])
        
        if not messages:
            return None
        
        message = messages[0]
        
        # Only handle text messages for MVP
        if message.get("type") != "text":
            return None
        
        phone_number = message["from"]
        text = message["text"]["body"]
        
        return phone_number, text
        
    except (KeyError, IndexError) as e:
        logger.error(f"Failed to parse webhook message: {e}")
        return None


async def send_message(to: str, text: str) -> bool:
    """
    Send a text message via WhatsApp Cloud API.
    Returns True if successful, False otherwise.
    """
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                WHATSAPP_API_URL,
                headers=headers,
                json=payload,
                timeout=10.0,
            )
            
        if response.status_code == 200:
            logger.info(f"Message sent to {to}")
            return True
        else:
            logger.error(f"Failed to send message: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending WhatsApp message: {e}")
        return False



