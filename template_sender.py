import httpx
import os
import logging

logger = logging.getLogger(__name__)

WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID")
API_URL = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"

async def send_template_to_lead(phone: str, name: str, inquiry_date: str, car_name: str):
    """Send utility template to initiate conversation."""
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "template",
        "template": {
            "name": "cancellation_confirmation",
            "language": {"code": "en_US"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": name},
                        {"type": "text", "text": inquiry_date},
                        {"type": "text", "text": car_name},
                        {"type": "text", "text": phone}
                    ]
                }
            ]
        }
    }
    
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient() as client:
        response = await client.post(API_URL, headers=headers, json=payload, timeout=10)
    
    if response.status_code == 200:
        logger.info(f"Template sent successfully to {phone}")
        return True
    else:
        logger.error(f"Failed to send template. Status: {response.status_code}")
        logger.error(f"Response: {response.text}")
        return False

