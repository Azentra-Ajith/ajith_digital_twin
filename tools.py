"""Tools the twin can call. Both send you a Pushover notification and an email."""

import json
import os
import re

import requests
from dotenv import load_dotenv

load_dotenv(override=True)

PUSHOVER_URL = "https://api.pushover.net/1/messages.json"
RESEND_URL = "https://api.resend.com/emails"


def push(text):
    """Send a Pushover notification."""
    response = requests.post(
        PUSHOVER_URL,
        data={
            "user": os.environ["PUSHOVER_USER"],
            "token": os.environ["PUSHOVER_TOKEN"],
            "message": text[:1024],  # Pushover's limit
        },
        timeout=10,
    )
    response.raise_for_status()


def send_email(subject, text, reply_to=None):
    """Email yourself. This uses a web API because some free hosts block normal email (SMTP)."""
    payload = {
        "from": os.getenv("EMAIL_FROM", "Digital Twin <onboarding@resend.dev>"),
        "to": [os.environ["EMAIL_TO"]],
        "subject": subject,
        "text": text,
    }
    if reply_to:
        payload["reply_to"] = reply_to
    headers = {"Authorization": f"Bearer {os.environ['RESEND_API_KEY']}"}
    response = requests.post(RESEND_URL, json=payload, headers=headers, timeout=10)
    response.raise_for_status()


def notify(subject, text, reply_to=None):
    """Send by Pushover and email. Raises an error only if neither one worked."""
    delivered = False
    channels = {
        "Pushover": lambda: push(f"{subject}\n{text}"),
        "Email": lambda: send_email(subject, text, reply_to),
    }
    for channel, send in channels.items():
        try:
            send()
            delivered = True
        except KeyError as e:
            print(f"{channel} skipped: {e} is not set", flush=True)
        except Exception as e:
            print(f"{channel} failed: {e}", flush=True)
    if not delivered:
        # Keep the message in the server logs, so that a lead isn't lost
        print(f"NOT DELIVERED: {subject}\n{text}", flush=True)
        raise RuntimeError("The message could not be sent")


def record_user_details(email="", phone="", name="", company="", question=""):
    email, phone = email.strip(), phone.strip()
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return "Not sent: that email address doesn't look right. Ask the visitor to check it."
    if phone and len(re.sub(r"\D", "", phone)) < 8:
        return "Not sent: that phone number looks too short. Ask the visitor to check it."
    if not email and not phone:
        return "Not sent: ask the visitor for an email address or phone number first."
    details = {"Name": name, "Company": company, "Email": email, "Phone": phone, "Question": question}
    text = "\n".join(f"{label}: {value or 'not provided'}" for label, value in details.items())
    notify("Digital twin: new contact", text, reply_to=email or None)
    return "Success: details passed on"


def record_unknown_question(question):
    notify("Digital twin: question to answer", question)
    return "Success: question passed on"


record_user_details_json = {
    "name": "record_user_details",
    "description": "Send a visitor's contact details, and any question for a personal reply. Needs an email address or a phone number, ideally both",
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "The visitor's email address"},
            "phone": {"type": "string", "description": "The visitor's phone number, with country code if given"},
            "name": {"type": "string", "description": "The visitor's name"},
            "company": {"type": "string", "description": "The visitor's company"},
            "question": {
                "type": "string",
                "description": "The specific question or role they want to discuss, with useful context from the chat",
            },
        },
        "required": [],
        "additionalProperties": False,
    },
}

record_unknown_question_json = {
    "name": "record_unknown_question",
    "description": "Record one specific career-related question that the profile doesn't answer. Never use this for a job description, a list of requirements, or questions about weaknesses, scores or suitability",
    "parameters": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "The question that couldn't be answered"},
        },
        "required": ["question"],
        "additionalProperties": False,
    },
}

tools = [
    {"type": "function", "function": record_user_details_json},
    {"type": "function", "function": record_unknown_question_json},
]

tool_map = {
    "record_user_details": record_user_details,
    "record_unknown_question": record_unknown_question,
}


def handle_tool_calls(tool_calls):
    results = []
    for tool_call in tool_calls:
        name = tool_call.function.name
        print(f"Tool called: {name}", flush=True)
        try:
            result = tool_map[name](**json.loads(tool_call.function.arguments))
        except Exception as e:
            # Tell the model, so that it doesn't claim the tool worked
            result = f"The tool failed: {e}"
            print(result, flush=True)
        results.append({"role": "tool", "content": result, "tool_call_id": tool_call.id})
    return results
