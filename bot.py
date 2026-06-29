import os
import logging
from dotenv import load_dotenv
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, CallbackQueryHandler, filters

import handlers
import presentation_handler

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

def main():
    load_dotenv()
    TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

    if not TOKEN:
        print("Error: Please set TELEGRAM_BOT_TOKEN in your .env file.")
        return

    # Create the application
    application = ApplicationBuilder().token(TOKEN).build()

    # ── Presentation ConversationHandler (must be registered FIRST
    #    so its /presentation command and callback patterns are matched
    #    before the catch-all CallbackQueryHandler below)
    presentation_handler.register(application)

    # ── Standard Command Handlers ──────────────────────────────────
    application.add_handler(CommandHandler("start", handlers.start_command))
    application.add_handler(CommandHandler("help",  handlers.help_command))
    application.add_handler(CommandHandler("music", handlers.music_command))

    # ── Catch-all Callback Query Handler (YouTube / Instagram buttons)
    # Must come AFTER presentation_handler.register() so pres_* callbacks
    # are handled by the ConversationHandler first.
    application.add_handler(CallbackQueryHandler(handlers.button_callback))

    # ── General message handler (AI chat, links, etc.) ─────────────
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handlers.handle_message))

    # ── Start ───────────────────────────────────────────────────────
    print("🤖 TelegramGPT Bot is up and running. Press Ctrl+C to stop.")
    application.run_polling()

if __name__ == "__main__":
    main()
