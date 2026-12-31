"""The digital twin chatbot. Run locally with: uv run app.py"""

import os

import gradio as gr
from dotenv import load_dotenv
from openai import OpenAI

from context import JOB_DESCRIPTION_REMINDER, NAME, TWIN_SYSTEM_PROMPT
from guardrail import LONG_MESSAGE, guard
from prompts import STARTER_PROMPTS
from styles import CSS, JS
from tools import handle_tool_calls, tools

load_dotenv(override=True)

MODEL_NAME = "gpt-5.4-mini"

# Limits that keep the cost of a public chatbot under control
MAX_MESSAGE_CHARS = 8000  # Long enough for a pasted job description
MAX_HISTORY_MESSAGES = 20
MAX_TOOL_ROUNDS = 3
MAX_OUTPUT_TOKENS = 2000

# Use the twin's own key, which has a usage limit. Fall back to the general key if it isn't set
KEY_NAME = "OPENAI_API_KEY_AJITH_DIGITAL_TWIN"
if not os.getenv(KEY_NAME):
    print(f"{KEY_NAME} is not set, using OPENAI_API_KEY", flush=True)
openai = OpenAI(api_key=os.getenv(KEY_NAME) or os.getenv("OPENAI_API_KEY"))


def to_text(content):
    """Gradio passes message content as a string or as a list of parts. Return plain text."""
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content if isinstance(part, dict))


def answer(message, history):
    if len(message) > MAX_MESSAGE_CHARS:
        return f"That message is too long for me. Please keep it under {MAX_MESSAGE_CHARS:,} characters."

    recent = [{"role": m["role"], "content": to_text(m["content"])} for m in history]
    messages = [
        {"role": "system", "content": TWIN_SYSTEM_PROMPT},
        *recent[-MAX_HISTORY_MESSAGES:],
        {"role": "user", "content": message},
    ]
    if len(message) >= LONG_MESSAGE:
        messages.append({"role": "system", "content": JOB_DESCRIPTION_REMINDER})

    try:
        for round_number in range(MAX_TOOL_ROUNDS + 1):
            response = openai.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=tools,
                # On the last round, the model has to answer in text
                tool_choice="auto" if round_number < MAX_TOOL_ROUNDS else "none",
                max_completion_tokens=MAX_OUTPUT_TOKENS,
            )
            reply = response.choices[0].message
            if not reply.tool_calls:
                break
            messages.append(reply)
            messages.extend(handle_tool_calls(reply.tool_calls))
        if not reply.content:
            return "Sorry, I couldn't put an answer together. Could you rephrase that?"
        return guard(openai, MODEL_NAME, message, reply.content)
    except Exception as e:
        print(f"Chat error: {type(e).__name__}: {e}", flush=True)
        return "Sorry, something went wrong on my side. Please try again in a moment."


def chat(message, history):
    """Answer, and show the starter prompts again under the reply."""
    options = [{"label": label, "value": question} for label, question in STARTER_PROMPTS]
    return gr.ChatMessage(content=answer(message, history), options=options)


demo = gr.ChatInterface(
    chat,
    title=f"{NAME} | Digital Twin",
    description=(
        "Welcome. I'm Ajith Kulath's digital twin, an AI agent he built to share his experience in "
        "AI governance, data, cybersecurity and technology project delivery."
        " Choose a question below or ask your own. "
        "If you'd like Ajith to reply personally, leave your email address and phone number in "
        "the chat. I'll notify him when you share your details or ask something I can't answer. "
        "As AI can make mistakes, please confirm important details with Ajith directly. "
        "Please keep each message under 8,000 characters."
    ),
    examples=[question for _, question in STARTER_PROMPTS],
    example_labels=[label for label, _ in STARTER_PROMPTS],
    cache_examples=False,
    chatbot=gr.Chatbot(show_label=False, height=580),
    textbox=gr.Textbox(
        placeholder="Ask about my experience, or paste a job description...",
        show_label=False,
        container=False,
        scale=7,
        submit_btn=True,
        stop_btn=True,
    ),
    concurrency_limit=5,
    api_visibility="private",
)

if __name__ == "__main__":
    demo.launch(css=CSS, js=JS, theme=gr.themes.Base())
