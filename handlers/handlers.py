import os
import re
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import downloader
import ai_agent

# Telegram max message length
MAX_MSG_LEN = 4096

# 🤖 Your bot username — shown in captions like the screenshot
BOT_USERNAME = "@YuklaydiBot"  # ← Change this to your actual bot username


# -----------------------------
# Helpers
# -----------------------------

def _friendly_download_error(error: str) -> str:
    err = error.lower()
    if "too large" in err or "50mb" in err:
        return "📦 This file is too large to send via Telegram (50MB limit). Try a lower quality option."
    if "private" in err or "login" in err or "sign in" in err:
        return "🔒 This video is private or requires login. I can't download it."
    if "not available" in err or "unavailable" in err:
        return "🚫 This video is not available in your region or has been removed."
    if "copyright" in err:
        return "⚠️ This video cannot be downloaded due to copyright restrictions."
    if "timeout" in err or "timed out" in err:
        return "⏱️ The download timed out. Please try again."
    if "network" in err or "connection" in err:
        return "🌐 Network issue while downloading. Please try again."
    return "😔 Could not download this content. It may be unavailable or restricted."


def _format_duration(seconds) -> str:
    if not seconds:
        return "0:00"
    seconds = int(seconds)
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _format_size(size_bytes) -> str:
    if not size_bytes:
        return ""
    mb = size_bytes / (1024 * 1024)
    return f"{mb:.1f} MB"


async def send_long_message(message, text: str):
    if len(text) <= MAX_MSG_LEN:
        await message.reply_text(text)
    else:
        for part in [text[i:i+MAX_MSG_LEN] for i in range(0, len(text), MAX_MSG_LEN)]:
            await message.reply_text(part)


# -----------------------------
# Commands
# -----------------------------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hello! I'm <b>TelegramGPT</b> — your smart assistant.\n\n"
        "Here's what I can do:\n"
        "🎵 Find &amp; send music — just ask!\n"
        "📺 Download YouTube videos or audio\n"
        "📸 Download Instagram reels/videos\n"
        "📝 Summarize YouTube videos\n"
        "⏰ Set reminders for you\n"
        "📊 Create PowerPoint presentations\n"
        "💬 Chat about anything!\n\n"
        "Send /help for more details.",
        parse_mode="HTML"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 <b>Here's what I can do:</b>\n\n"
        "💬 <b>Chat</b> — Just talk to me naturally!\n"
        "📺 <b>YouTube</b> — Send a YouTube link to pick quality and download video or audio.\n"
        "📸 <b>Instagram</b> — Send an Instagram link to download the video.\n"
        "🎵 <b>Music</b> — Ask me to find a song, or use /music &lt;song name&gt;.\n"
        "⏰ <b>Reminders</b> — Say 'remind me in 10 minutes to drink water'.\n"
        "📊 <b>Presentations</b> — Use /presentation to create a PowerPoint slide deck.\n\n"
        "I'm powered by Gemini AI and always ready to help! 🚀",
        parse_mode="HTML"
    )


async def music_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = " ".join(context.args)
    if not query:
        await update.message.reply_text(
            "🎵 Please provide a song name.\nExample: /music Despacito"
        )
        return
    await process_music_search(update.message, query)


async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    chat_id, message = job.data
    await context.bot.send_message(
        chat_id=chat_id,
        text=f"⏰ <b>Reminder:</b> {message}",
        parse_mode="HTML"
    )


# -----------------------------
# Main message handler
# -----------------------------

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    chat_id = update.message.chat_id

    # --- YouTube links ---
    if "youtube.com" in text or "youtu.be" in text:
        status_msg = await update.message.reply_text(
            "🔍 Fetching video info...",
            reply_to_message_id=update.message.message_id
        )

        info = await asyncio.to_thread(downloader.get_video_info, text)

        if "error" in info:
            await status_msg.edit_text("😔 Could not fetch video info. Please check the link and try again.")
            return

        title     = info["title"]
        heights   = info.get("heights", [])
        thumbnail = info.get("thumbnail")
        duration  = info.get("duration", 0)

        # Build quality buttons like the screenshot
        # Mark slow qualities (360p, 480p) with ⏳, fast ones without
        SLOW_THRESHOLD = 480
        keyboard = []
        row = []
        for h in heights:
            label = f"🎬 {h}p ⏳" if h <= SLOW_THRESHOLD else f"🎬 {h}p"
            row.append(InlineKeyboardButton(label, callback_data=f"yt_vid_{h}"))
            if len(row) == 2:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)
        keyboard.append([InlineKeyboardButton("🎵 Audio", callback_data="yt_aud")])
        keyboard.append([InlineKeyboardButton("📝 Summarize", callback_data="yt_sum")])

        reply_markup = InlineKeyboardMarkup(keyboard)

        caption = (
            f"🎬 <b>{title}</b>\n"
            f"⏱ {_format_duration(duration)}"
        )

        await status_msg.delete()

        # Send thumbnail + buttons like screenshot 2
        if thumbnail:
            try:
                await update.message.reply_photo(
                    photo=thumbnail,
                    caption=caption,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                    reply_to_message_id=update.message.message_id
                )
                return
            except Exception:
                pass

        # Fallback: text with buttons
        await update.message.reply_text(
            caption,
            parse_mode="HTML",
            reply_markup=reply_markup,
            reply_to_message_id=update.message.message_id
        )
        return

    # --- Instagram links ---
    if "instagram.com" in text:
        status_msg = await update.message.reply_text(
            "📸 Instagram link detected! Downloading video...",
            reply_to_message_id=update.message.message_id
        )
        result = await asyncio.to_thread(downloader.download_video, text)
        if "error" in result:
            await status_msg.edit_text(_friendly_download_error(result["error"]))
        else:
            title    = result.get("title", "")
            duration = result.get("duration", 0)
            filesize = result.get("filesize", 0)
            caption = (
                f"📸 <b>{title}</b>\n"
                f"⏱ {_format_duration(duration)}  •  {_format_size(filesize)}\n"
                f"👉 {BOT_USERNAME}"
            )
            try:
                await update.message.reply_video(
                    video=open(result["filepath"], 'rb'),
                    caption=caption,
                    parse_mode="HTML",
                    reply_to_message_id=update.message.message_id,
                    supports_streaming=True,
                    width=result.get("width"),
                    height=result.get("height"),
                )
                await status_msg.delete()
            except Exception:
                await status_msg.edit_text(
                    "📦 Downloaded but couldn't send the video. It might be too large (50MB limit)."
                )
            finally:
                if os.path.exists(result["filepath"]):
                    os.remove(result["filepath"])
        return

    # --- Pass to AI ---
    await context.bot.send_chat_action(chat_id=chat_id, action="typing")
    ai_resp = await asyncio.to_thread(ai_agent.get_ai_response, chat_id, text)

    # Music intent
    music_match = re.search(r"\[MUSIC_SEARCH:\s*(.*?)\]", ai_resp)
    if music_match:
        await process_music_search(update.message, music_match.group(1).strip())
        return

    # Reminder intent
    reminder_match = re.search(r"\[REMINDER:\s*(\d+)\s*\|\s*(.*?)\]", ai_resp)
    if reminder_match:
        try:
            delay_seconds   = int(reminder_match.group(1).strip())
            reminder_message = reminder_match.group(2).strip()

            context.job_queue.run_once(
                send_reminder,
                delay_seconds,
                chat_id=chat_id,
                data=(chat_id, reminder_message)
            )

            if delay_seconds < 60:
                time_str = f"{delay_seconds} seconds"
            elif delay_seconds < 3600:
                time_str = f"{delay_seconds // 60} minutes"
            else:
                time_str = f"{delay_seconds // 3600} hours"

            await update.message.reply_text(
                f"⏰ Got it! I'll remind you in <b>{time_str}</b>:\n<i>{reminder_message}</i>",
                parse_mode="HTML"
            )
            return
        except Exception:
            await update.message.reply_text(
                "😔 I understood your reminder but couldn't schedule it. Please try again."
            )
            return

    # Normal AI reply — plain text (no parse mode to avoid * _ conflicts)
    await send_long_message(update.message, ai_resp)


# -----------------------------
# Music search
# -----------------------------

async def process_music_search(message, query: str):
    status_msg = await message.reply_text(
        f"🔍 Searching for <b>{query}</b>...",
        parse_mode="HTML"
    )
    result = await asyncio.to_thread(downloader.search_and_download_music, query)
    if "error" in result:
        await status_msg.edit_text(
            f"😔 Couldn't find or download that song.\n{_friendly_download_error(result['error'])}"
        )
        return

    title    = result.get("title", query)
    artist   = result.get("artist", "Unknown Artist")
    duration = result.get("duration", 0)
    filesize = result.get("filesize", 0)

    # Caption like screenshot 1: title, duration + size, bot username
    caption = (
        f"🎵 <b>{title}</b>\n"
        f"⏱ {_format_duration(duration)}  •  {_format_size(filesize)}\n"
        f"👉 {BOT_USERNAME}"
    )

    try:
        await message.reply_audio(
            audio=open(result["filepath"], 'rb'),
            title=title,
            performer=artist,
            duration=duration,
            caption=caption,
            parse_mode="HTML"
        )
        await status_msg.delete()
    except Exception:
        await status_msg.edit_text(
            "📦 Found the song but couldn't send it — the file might be too large (50MB limit)."
        )
    finally:
        if os.path.exists(result["filepath"]):
            os.remove(result["filepath"])


# -----------------------------
# Button callback
# -----------------------------

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data

    if not query.message.reply_to_message:
        await query.edit_message_caption(
            "😔 I lost track of the original link. Please send it again."
        ) if query.message.photo else await query.edit_message_text(
            "😔 I lost track of the original link. Please send it again."
        )
        return

    url = query.message.reply_to_message.text

    # --- YouTube Video by height ---
    if action.startswith("yt_vid_"):
        height_str = action.replace("yt_vid_", "")
        height     = int(height_str) if height_str.isdigit() else None
        label      = f"{height}p" if height else "best"

        # Edit caption or text to show downloading status
        status_text = f"⏳ Downloading {label} video... Please wait."
        try:
            await query.edit_message_caption(status_text)
        except Exception:
            await query.edit_message_text(status_text)

        result = await asyncio.to_thread(downloader.download_video, url, height=height)

        if "error" in result:
            err_text = _friendly_download_error(result["error"])
            try:
                await query.edit_message_caption(err_text)
            except Exception:
                await query.edit_message_text(err_text)
            return

        title    = result.get("title", "YouTube Video")
        duration = result.get("duration", 0)
        filesize = result.get("filesize", 0)
        res      = result.get("height") or label

        # Caption like screenshot 3: title, link, quality, bot tag
        caption = (
            f"🎬 <b>{title}</b>\n\n"
            f"🔗 {url}\n"
            f"📺 {res}p\n"
            f"⏱ {_format_duration(duration)}  •  {_format_size(filesize)}\n"
            f"👉 {BOT_USERNAME}"
        )

        try:
            await context.bot.send_video(
                chat_id=query.message.chat_id,
                video=open(result["filepath"], 'rb'),
                caption=caption,
                parse_mode="HTML",
                reply_to_message_id=query.message.reply_to_message.message_id,
                supports_streaming=True,
                width=result.get("width"),
                height=result.get("height"),
            )
            await query.delete_message()
        except Exception:
            err_text = (
                "📦 Downloaded but couldn't send — the video might be too large (50MB limit).\n"
                "Try a lower quality option."
            )
            try:
                await query.edit_message_caption(err_text)
            except Exception:
                await query.edit_message_text(err_text)
        finally:
            if os.path.exists(result["filepath"]):
                os.remove(result["filepath"])

    # --- YouTube Audio ---
    elif action == "yt_aud":
        try:
            await query.edit_message_caption("⏳ Downloading audio (MP3)... Please wait.")
        except Exception:
            await query.edit_message_text("⏳ Downloading audio (MP3)... Please wait.")

        result = await asyncio.to_thread(downloader.download_audio, url)

        if "error" in result:
            err_text = _friendly_download_error(result["error"])
            try:
                await query.edit_message_caption(err_text)
            except Exception:
                await query.edit_message_text(err_text)
            return

        title    = result.get("title", "YouTube Audio")
        duration = result.get("duration", 0)
        filesize = result.get("filesize", 0)

        caption = (
            f"🎵 <b>{title}</b>\n"
            f"⏱ {_format_duration(duration)}  •  {_format_size(filesize)}\n"
            f"👉 {BOT_USERNAME}"
        )

        try:
            await context.bot.send_audio(
                chat_id=query.message.chat_id,
                audio=open(result["filepath"], 'rb'),
                title=title,
                duration=duration,
                caption=caption,
                parse_mode="HTML",
                reply_to_message_id=query.message.reply_to_message.message_id
            )
            await query.delete_message()
        except Exception:
            err_text = "📦 Downloaded but couldn't send — the audio file might be too large (50MB limit)."
            try:
                await query.edit_message_caption(err_text)
            except Exception:
                await query.edit_message_text(err_text)
        finally:
            if os.path.exists(result["filepath"]):
                os.remove(result["filepath"])

    # --- YouTube Summarize ---
    elif action == "yt_sum":
        try:
            await query.edit_message_caption("📝 Fetching transcript and summarizing... This may take a moment.")
        except Exception:
            await query.edit_message_text("📝 Fetching transcript and summarizing... This may take a moment.")

        # Progress callback — updates status message when falling back to audio
        async def progress(msg: str):
            try:
                await query.edit_message_caption(msg)
            except Exception:
                try:
                    await query.edit_message_text(msg)
                except Exception:
                    pass

        summary = await ai_agent.summarize_youtube_video(url, progress_callback=progress)
        full    = f"📝 <b>YouTube Summary:</b>\n\n{summary}"

        if len(full) > MAX_MSG_LEN:
            parts = [summary[i:i+MAX_MSG_LEN] for i in range(0, len(summary), MAX_MSG_LEN)]
            try:
                await query.edit_message_caption(
                    f"📝 <b>YouTube Summary (Part 1):</b>\n\n{parts[0]}", parse_mode="HTML"
                )
            except Exception:
                await query.edit_message_text(
                    f"📝 <b>YouTube Summary (Part 1):</b>\n\n{parts[0]}", parse_mode="HTML"
                )
            for i, part in enumerate(parts[1:], start=2):
                await context.bot.send_message(
                    chat_id=query.message.chat_id,
                    text=f"📝 <b>YouTube Summary (Part {i}):</b>\n\n{part}",
                    parse_mode="HTML"
                )
        else:
            try:
                await query.edit_message_caption(full, parse_mode="HTML")
            except Exception:
                await query.edit_message_text(full, parse_mode="HTML")