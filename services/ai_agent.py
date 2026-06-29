import os
import asyncio
import re
from google import genai
from google.genai import types
from dotenv import load_dotenv

import downloader

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

SYSTEM_INSTRUCTION = """
You are TelegramGPT, a smart and helpful AI assistant in a Telegram bot.
You chat with the user and assist them with questions, tasks, or casual conversation.
Keep your responses concise and to the point — avoid unnecessarily long replies.

CRITICAL INSTRUCTION 1 (MUSIC): If the user explicitly asks you to find, search for, or download a specific song or music in their message, reply EXACTLY like:
[MUSIC_SEARCH: song name]

CRITICAL INSTRUCTION 2 (REMINDER): If the user asks you to set a reminder, reply EXACTLY like:
[REMINDER: delay_in_seconds | message]

If neither intent is detected, respond normally.
"""

client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

# Chat memory per Telegram user
chat_sessions: dict[int, list] = {}

# Max messages to keep per user to avoid bloat
MAX_HISTORY = 20


def _friendly_error(e: Exception) -> str:
    """Convert any API exception into a user-friendly message."""
    err = str(e)

    if "429" in err or "RESOURCE_EXHAUSTED" in err:
        # Try to extract retry delay from the error message
        retry_match = re.search(r"retry.*?(\d+)s", err, re.IGNORECASE)
        retry_hint = f" Please try again in about {retry_match.group(1)} seconds." if retry_match else " Please try again in a moment."
        return f"⚠️ I'm a little overwhelmed right now (rate limit reached).{retry_hint}"

    if "403" in err or "PERMISSION_DENIED" in err:
        return "🔑 There's an issue with the AI API key. Please contact the bot admin."

    if "404" in err or "NOT_FOUND" in err:
        return "🔧 The AI model is temporarily unavailable. Please try again later."

    if "500" in err or "INTERNAL" in err:
        return "😵 The AI service ran into an internal error. Please try again in a moment."

    if "503" in err or "UNAVAILABLE" in err:
        return "🌐 The AI service is temporarily unavailable. Please try again shortly."

    if "deadline" in err.lower() or "timeout" in err.lower():
        return "⏱️ The request timed out. Please try again."

    # Generic fallback — no raw error shown to user
    return "😔 Something went wrong on my end. Please try again in a moment."


def get_ai_response(chat_id: int, user_message: str) -> str:
    if not GEMINI_API_KEY or not client:
        return "⚙️ The bot is not configured yet. Please set the Gemini API key and restart."

    try:
        if chat_id not in chat_sessions:
            chat_sessions[chat_id] = []

        # Add user message
        chat_sessions[chat_id].append(
            types.Content(
                role="user",
                parts=[types.Part(text=user_message)]
            )
        )

        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=chat_sessions[chat_id],
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION
            )
        )

        text = response.text.strip() if response.text else "🤔 I couldn't come up with a response. Please try again."

        # Save assistant reply
        chat_sessions[chat_id].append(
            types.Content(
                role="model",
                parts=[types.Part(text=text)]
            )
        )

        # Trim history to avoid memory bloat
        if len(chat_sessions[chat_id]) > MAX_HISTORY:
            chat_sessions[chat_id] = chat_sessions[chat_id][-MAX_HISTORY:]

        return text

    except Exception as e:
        # Remove the last user message from history since it failed
        if chat_id in chat_sessions and chat_sessions[chat_id]:
            chat_sessions[chat_id].pop()
        return _friendly_error(e)


def clear_chat_history(chat_id: int):
    if chat_id in chat_sessions:
        del chat_sessions[chat_id]


async def summarize_youtube_video(url: str) -> str:
    """Summarize a YouTube video using its transcript."""
    if not GEMINI_API_KEY or not client:
        return "⚙️ The bot is not configured yet. Please set the Gemini API key and restart."

    transcript = await asyncio.to_thread(downloader.get_youtube_transcript, url)

    if not transcript or str(transcript).startswith("Error"):
        return (
            "📄 Could not fetch the transcript for this video.\n"
            "The video may not have captions or subtitles enabled."
        )

    try:
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.0-flash",
            contents=(
                "Please provide a clear and comprehensive summary of this "
                f"YouTube video transcript:\n\n{transcript}"
            )
        )

        return response.text.strip() if response.text else "🤔 Could not generate a summary. Please try again."

    except Exception as e:
        return f"📹 Summarization failed. {_friendly_error(e)}"
