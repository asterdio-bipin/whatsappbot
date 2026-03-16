"""
WhatsApp Chatbot MVP — FastAPI + LangGraph
"""

import os
import logging
import json
from fastapi import FastAPI, Request, Response, BackgroundTasks
from dotenv import load_dotenv

# Load env vars before importing modules that use them
load_dotenv()

from whatsapp import parse_message, send_message, verify_webhook_signature
from graph import get_ai_response
from template_sender import send_template_to_lead
# --- Logging ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# --- App ---
app = FastAPI(title="WhatsApp Chatbot")

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")


# ============================
# Webhook Verification (GET)
# ============================
@app.get("/webhook")
async def verify_webhook(request: Request):
    """
    Meta sends a GET request to verify your webhook URL.
    You must echo back the 'hub.challenge' value if the verify token matches.
    """
    params = request.query_params
    mode = params.get("hub.mode")
    token = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == VERIFY_TOKEN:
        logger.info("Webhook verified successfully")
        return Response(content=challenge, media_type="text/plain")
    else:
        logger.warning("Webhook verification failed")
        return Response(content="Forbidden", status_code=403)


# ============================
# Incoming Messages (POST)
# ============================
@app.post("/webhook")
async def handle_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Meta sends incoming WhatsApp messages here.
    We return 200 immediately (required within 5 seconds),
    then process the message in a background task.
    """
    raw_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256")

    if not verify_webhook_signature(raw_body, signature):
        logger.warning("Webhook rejected due to failed signature verification")
        return Response(content="Forbidden", status_code=403)

    body = json.loads(raw_body.decode("utf-8"))

    parsed = parse_message(body)
    if parsed is None:
        # Not a text message or status update — acknowledge and ignore
        return Response(content="OK", status_code=200)

    phone_number, user_message = parsed
    logger.info(f"Message from {phone_number}: {user_message}")

    # Process in background so we return 200 quickly
    background_tasks.add_task(process_message, phone_number, user_message)

    return Response(content="OK", status_code=200)

# ============================
# Lead Contact Endpoint
# ============================
@app.post("/contact-lead")
async def create_lead(lead_data: dict):
    """
    Create a new lead and send WhatsApp utility template.
    Expected JSON: {"phone": "977...", "name": "...", "inquiry_date": "...", "car_name": "..."}
    """
    try:
        # Send template immediately
        success = await send_template_to_lead(
            phone=lead_data["phone"],
            name=lead_data["name"],
            inquiry_date=lead_data["inquiry_date"],
            car_name=lead_data["car_name"]
        )
        
        if success:
            logger.info(f"Template sent to {lead_data['phone']}")
            return {"status": "success", "message": "Lead created, template sent"}
        else:
            return {"status": "error", "message": "Failed to send template"}
            
    except KeyError as e:
        return {"status": "error", "message": f"Missing required field: {e}"}
    except Exception as e:
        logger.error(f"Error creating lead: {e}")
        return {"status": "error", "message": str(e)}


async def process_message(phone_number: str, user_message: str):
    """
    Background task: run LangGraph agent and send the reply via WhatsApp.
    """
    try:
        ai_response = await get_ai_response(user_message, phone_number)
        logger.info(f"AI response for {phone_number}: {ai_response[:100]}...")

        await send_message(to=phone_number, text=ai_response)

    except Exception as e:
        logger.error(f"Error processing message from {phone_number}: {e}")
        # Send a fallback message so the user isn't left hanging
        await send_message(
            to=phone_number,
            text="Sorry, something went wrong. Please try again in a moment.",
        )


# ============================
# Health Check
# ============================
@app.get("/health")
async def health():
    return {"status": "ok"}


