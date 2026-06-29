# TelegramGPT Bot 🤖🎥

A multi-functional, modular Telegram bot designed to download videos, generate smart AI summaries, handle context-aware AI conversations, and manage tasks/reminders directly within your chat interface.

## 🌟 Features

- **🤖 AI Conversational Agent:** Interactive, context-aware chat powered by the Google Gemini API.
- **📝 Text & Transcript Summarizer:** Instantly processes text or media transcripts into concise, structured summaries.
- **🎥 Video Downloader:** Downloads media from supported video links seamlessly inside Telegram.
- **⏰ Smart Reminders:** Set custom reminders and notifications to keep track of your schedule.
- **📊 Presentation Utilities:** Built-in modular tools for handling structured presentation formatting and building slide configurations.

## 🛠️ Architecture & Tech Stack

This project is fully modularized to ensure separation of concerns, scalability, and clean code principles:

- **Language:** Python
- **Libraries:** `python-telegram-bot`, `google-generativeai`
- **Structure:**
  - `bot.py` - Main entry point to initialize and start the bot polling.
  - `handlers/` - Individual modules managing Telegram commands and user updates.
  - `services/` - Independent business logic including the AI Engine (`ai_agent`) and downloading tools.
  - `test/` - Local environment debugging scripts and validation trials.

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- A Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- A Google Gemini API Key (from Google AI Studio)

### Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/YOUR_USERNAME/TelegramGPT_bot.git](https://github.com/YOUR_USERNAME/TelegramGPT_bot.git)
   cd TelegramGPT_bot