"""
presentation_handler.py
────────────────────────
Standalone presentation-maker feature for TelegramGPT bot.

Add to bot.py:
    import presentation_handler
    presentation_handler.register(application)
"""

import os
import json
import asyncio
import subprocess
import tempfile
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

# ── Conversation states ────────────────────────────────────────────────────────
TOPIC   = 1   # waiting for topic / description
STYLE   = 2   # waiting for style choice
CONFIRM = 3   # waiting for final confirm or edit

# ── Path to the Node.js builder script ────────────────────────────────────────
BUILDER_SCRIPT = os.path.join(os.path.dirname(__file__), "presentation_builder.js")

# ── Style options shown to user ───────────────────────────────────────────────
STYLES = {
    "minimalist": "⬜ Minimalist — clean white, black text, no clutter",
    "corporate":  "🏢 Corporate — navy blue, professional & polished",
    "dark":       "🌑 Dark Mode — deep dark bg, red accents, premium feel",
    "nature":     "🌿 Nature — forest greens, calm & organic",
    "bold":       "🔥 Bold & Vibrant — coral + navy, high energy",
    "ocean":      "🌊 Ocean — deep blue tones, trustworthy & cool",
}

# ── AI content generator (uses Gemini via ai_agent client) ────────────────────

def generate_slide_content(topic: str, requirements: str) -> dict:
    """
    Call Gemini to generate structured slide content.
    Returns a dict with title, subtitle, slides[], endMessage, endSubtext.
    """
    try:
        import ai_agent
        from google.genai import types

        prompt = f"""
You are a professional presentation designer. Create a complete slide deck based on:

TOPIC: {topic}
REQUIREMENTS: {requirements}

Reply ONLY with valid JSON (no markdown, no code fences) in this exact structure:
{{
  "title": "Presentation Title",
  "subtitle": "Optional subtitle or tagline",
  "slides": [
    {{
      "title": "Slide Title",
      "points": [
        "Point one text here",
        "Point two text here",
        "LabelName: description with colon for card style"
      ]
    }}
  ],
  "endMessage": "Thank You!",
  "endSubtext": "Questions or contact info"
}}

Rules:
- Generate 6 to 10 content slides (not counting title/end slides)
- Each slide should have 2 to 6 points
- Keep points concise (max 15 words each)
- Use "Label: description" format when the point has a clear category
- Make it genuinely useful and well-structured
- Reply with ONLY the JSON, nothing else
"""

        client = ai_agent.client
        if not client:
            return {"error": "AI client not configured."}

        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction="You are a JSON generator. Output only valid JSON."
            )
        )

        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
        text = text.strip()

        return json.loads(text)

    except json.JSONDecodeError as e:
        return {"error": f"AI returned invalid JSON: {str(e)}"}
    except Exception as e:
        return {"error": str(e)}


def build_pptx(config: dict, output_path: str) -> bool:
    """Run the Node.js builder and return True on success."""
    config["outputPath"] = output_path
    result = subprocess.run(
        ["node", BUILDER_SCRIPT],
        input=json.dumps(config),
        capture_output=True,
        text=True,
        timeout=60
    )
    return result.returncode == 0 and result.stdout.startswith("OK:")


# ── Keyboard helpers ───────────────────────────────────────────────────────────

def style_keyboard():
    rows = []
    for key, label in STYLES.items():
        rows.append([InlineKeyboardButton(label, callback_data=f"pres_style_{key}")])
    rows.append([InlineKeyboardButton("❌ Cancel", callback_data="pres_cancel")])
    return InlineKeyboardMarkup(rows)


def confirm_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Generate Presentation", callback_data="pres_generate")],
        [InlineKeyboardButton("🎨 Change Style",          callback_data="pres_change_style")],
        [InlineKeyboardButton("📝 Change Topic/Details",  callback_data="pres_change_topic")],
        [InlineKeyboardButton("❌ Cancel",                callback_data="pres_cancel")],
    ])


# ── Handlers ───────────────────────────────────────────────────────────────────

async def start_presentation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Entry point — /presentation command."""
    context.user_data.clear()
    await update.message.reply_text(
        "📊 <b>Presentation Maker</b>\n\n"
        "Let's build your slide deck step by step!\n\n"
        "📝 <b>Step 1 of 3 — Topic &amp; Details</b>\n\n"
        "Tell me what your presentation is about. Include:\n"
        "• The main topic\n"
        "• Target audience\n"
        "• Key points you want covered\n"
        "• Number of slides you want (optional)\n"
        "• Any specific requirements\n\n"
        "<i>Example: \"Climate change for high school students, covering causes, "
        "effects, and solutions. About 8 slides.\"</i>",
        parse_mode="HTML"
    )
    return TOPIC


async def receive_topic(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """User sent topic/requirements — ask for style."""
    topic_text = update.message.text.strip()
    if len(topic_text) < 10:
        await update.message.reply_text(
            "📝 Please give a bit more detail about your presentation topic."
        )
        return TOPIC

    context.user_data["topic"] = topic_text

    await update.message.reply_text(
        "🎨 <b>Step 2 of 3 — Choose a Style</b>\n\n"
        "Pick the visual style for your presentation:",
        parse_mode="HTML",
        reply_markup=style_keyboard()
    )
    return STYLE


async def receive_style(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """User picked a style — show summary and confirm."""
    query = update.callback_query
    await query.answer()

    style_key = query.data.replace("pres_style_", "")
    context.user_data["style"] = style_key

    topic   = context.user_data.get("topic", "")
    style_label = STYLES.get(style_key, style_key)

    await query.edit_message_text(
        "✅ <b>Step 3 of 3 — Review &amp; Generate</b>\n\n"
        f"📋 <b>Topic/Details:</b>\n<i>{topic}</i>\n\n"
        f"🎨 <b>Style:</b> {style_label}\n\n"
        "Everything looks good? Press <b>Generate</b> to build your presentation!\n"
        "<i>This usually takes 15–30 seconds.</i>",
        parse_mode="HTML",
        reply_markup=confirm_keyboard()
    )
    return CONFIRM


async def handle_confirm_buttons(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle the confirm/edit/cancel buttons."""
    query = update.callback_query
    await query.answer()
    action = query.data

    if action == "pres_cancel":
        await query.edit_message_text(
            "❌ Presentation cancelled. Send /presentation anytime to start again."
        )
        context.user_data.clear()
        return ConversationHandler.END

    if action == "pres_change_style":
        await query.edit_message_text(
            "🎨 <b>Choose a new style:</b>",
            parse_mode="HTML",
            reply_markup=style_keyboard()
        )
        return STYLE

    if action == "pres_change_topic":
        await query.edit_message_text(
            "📝 <b>Send your updated topic and requirements:</b>",
            parse_mode="HTML"
        )
        return TOPIC

    if action == "pres_generate":
        await query.edit_message_text(
            "⚙️ <b>Generating your presentation...</b>\n\n"
            "🤖 Step 1/3 — AI is writing slide content...",
            parse_mode="HTML"
        )

        topic  = context.user_data.get("topic", "")
        style  = context.user_data.get("style", "minimalist")

        # Step 1: Generate content with Gemini
        slide_config = await asyncio.to_thread(
            generate_slide_content, topic, topic
        )

        if "error" in slide_config:
            await query.edit_message_text(
                f"😔 Failed to generate slide content.\n{slide_config['error']}\n\n"
                "Please try again with /presentation"
            )
            context.user_data.clear()
            return ConversationHandler.END

        await query.edit_message_text(
            "⚙️ <b>Generating your presentation...</b>\n\n"
            "✅ Step 1/3 — Slide content ready!\n"
            "🎨 Step 2/3 — Building slides...",
            parse_mode="HTML"
        )

        # Step 2: Build the PPTX
        slide_config["style"] = style
        with tempfile.NamedTemporaryFile(suffix=".pptx", delete=False) as f:
            output_path = f.name

        success = await asyncio.to_thread(build_pptx, slide_config, output_path)

        if not success or not os.path.exists(output_path):
            await query.edit_message_text(
                "😔 Failed to build the presentation file. Please try again with /presentation"
            )
            context.user_data.clear()
            return ConversationHandler.END

        await query.edit_message_text(
            "⚙️ <b>Generating your presentation...</b>\n\n"
            "✅ Step 1/3 — Slide content ready!\n"
            "✅ Step 2/3 — Slides built!\n"
            "📤 Step 3/3 — Sending file...",
            parse_mode="HTML"
        )

        # Step 3: Send the file
        slide_count = len(slide_config.get("slides", []))
        style_label = STYLES.get(style, style)
        caption = (
            f"📊 <b>{slide_config['title']}</b>\n"
            f"🗂 {slide_count} slides  •  {style_label.split('—')[0].strip()}\n"
            f"✅ Ready to open in PowerPoint or Google Slides!"
        )

        try:
            await query.message.reply_document(
                document=open(output_path, "rb"),
                filename=f"{slide_config['title'][:40]}.pptx",
                caption=caption,
                parse_mode="HTML"
            )
            await query.delete_message()
        except Exception as e:
            await query.edit_message_text(
                f"😔 Presentation was created but couldn't be sent: {str(e)}"
            )
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)

        context.user_data.clear()
        return ConversationHandler.END

    return CONFIRM


async def cancel_presentation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handle /cancel during conversation."""
    context.user_data.clear()
    await update.message.reply_text(
        "❌ Presentation cancelled. Send /presentation anytime to start again."
    )
    return ConversationHandler.END


# ── Registration ───────────────────────────────────────────────────────────────

def register(application):
    """
    Call this from bot.py to register all presentation handlers.

    Usage in bot.py:
        import presentation_handler
        presentation_handler.register(application)
    """
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("presentation", start_presentation)],
        states={
            TOPIC: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receive_topic),
            ],
            STYLE: [
                CallbackQueryHandler(receive_style,         pattern="^pres_style_"),
                CallbackQueryHandler(handle_confirm_buttons, pattern="^pres_cancel$"),
            ],
            CONFIRM: [
                CallbackQueryHandler(handle_confirm_buttons, pattern="^pres_"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_presentation)],
        per_user=True,
        per_chat=True,
    )

    application.add_handler(conv_handler)
