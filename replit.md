# ShuffleGram Bot

## Overview

ShuffleGram is a Telegram bot (v3.0) that enables users to share and discover content through a shuffle/randomization system. The bot supports features including content uploading, XP rewards, referral systems, threaded comments, like/dislike voting, content saving, reporting, and an admin panel. It's designed to work both in private chats and Telegram groups.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Core Technology Stack
- **Runtime**: Python
- **Bot Framework**: python-telegram-bot (telegram.ext)
- **Web Server**: Flask (for keep-alive functionality)
- **Data Storage**: SQLite database (shufflegram.db)

### Application Components

#### 1. Telegram Bot Core
- Uses `python-telegram-bot` library with Application, CommandHandler, MessageHandler, and CallbackQueryHandler
- Supports inline keyboards and reply keyboards for user interaction
- Implements callback queries for interactive button responses
- Async architecture using Python's asyncio

#### 2. Keep-Alive Server
- Flask web server running on port 8080
- Runs in a separate daemon thread to prevent blocking the bot
- Provides a health check endpoint at root path (`/`)
- Required for hosting platforms that need HTTP endpoints to stay alive

#### 3. Data Persistence
- **Primary**: SQLite database (`shufflegram.db`) with row factory for dict-like access
- Users table stores user ID and XP points
- Connection timeout set to 10 seconds for concurrent access handling

#### 4. Content Management Features
- **XP System**: Users earn experience points for activity
- **Upload System**: Content submission with unique tracking
- **Shuffle**: Random content discovery mechanism
- **Engagement**: Like/dislike voting and threaded comments
- **Moderation**: Save, report functionality, and admin panel

### Environment Configuration
- `BOT_TOKEN`: Telegram bot API token (required)
- `ADMIN_ID`: Primary admin user ID (defaults to 8145864430)

### Design Decisions

**SQLite over JSON files**: The main application uses SQLite for better concurrent access handling and data integrity, though legacy code references JSON storage.

**Flask keep-alive pattern**: A minimal Flask server runs alongside the bot to satisfy hosting platforms (like Replit) that require an HTTP endpoint to keep the application running.

**Threaded architecture**: The Flask server runs in a daemon thread, allowing the main thread to handle the Telegram bot's async event loop.

## External Dependencies

### Python Packages
- `python-telegram-bot`: Telegram Bot API wrapper with async support
- `flask`: Lightweight web framework for keep-alive server
- `python-dotenv`: Environment variable management
- `telegram`: Core Telegram library
- `telethon`: Alternative Telegram client library (may be used for advanced features)

### External Services
- **Telegram Bot API**: Primary communication channel for the bot
- **Telegram Channels**: Bot checks membership for required channel subscriptions

### Database
- **SQLite**: Local file-based database (`shufflegram.db`) - no external database server required