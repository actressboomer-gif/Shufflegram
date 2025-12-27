# ShuffleGram Bot

## Overview

ShuffleGram is a Telegram bot (v3.0 "Threaded Comments Edition") that enables users to share and discover content through a shuffle/randomization system. Users can upload content, earn XP through referrals and activity, shuffle to discover random posts, and engage with content through likes, dislikes, comments, saves, and reports. The bot supports group functionality, multi-admin controls, and content moderation with NSFW filtering.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Core Technology Stack
- **Runtime**: Python
- **Bot Framework**: python-telegram-bot (telegram.ext) with async support
- **Web Server**: Flask (keep-alive functionality for hosting platforms)
- **Data Storage**: SQLite database (shufflegram.db)

### Application Components

#### 1. Telegram Bot Core
- Uses `python-telegram-bot` library with Application pattern
- Implements CommandHandler, MessageHandler, and CallbackQueryHandler for different interaction types
- Supports InlineKeyboardMarkup and ReplyKeyboardMarkup for interactive UI
- Async/await pattern throughout for non-blocking operations

#### 2. Keep-Alive Server
- Flask web server running on port 8080 in a daemon thread
- Provides health check endpoint at root path returning "ShuffleGram Running ✅"
- Prevents hosting platforms from spinning down inactive instances
- Runs separately from the main bot event loop

#### 3. Database Layer
- SQLite database with row factory for dict-like access
- Connection timeout of 10 seconds to handle concurrent access
- Users table tracks: id, xp, and other user-related data
- Additional tables for posts, comments, reports, and referrals

#### 4. Content & Moderation System
- Upload system with unique post IDs
- Like/Dislike engagement tracking
- Threaded comments on posts
- Save functionality for bookmarking content
- Report system for flagging inappropriate content
- NSFW keyword filtering on uploads

### Key Features
- **XP & Referral System**: Users earn XP through activity and referring others
- **Shuffle Discovery**: Random content delivery to users
- **Admin Panel**: Administrative controls for content and user management
- **Group Support**: Bot operates in both private chats and Telegram groups

### Environment Configuration
- `BOT_TOKEN`: Telegram Bot API token (required)
- `ADMIN_ID`: Primary admin user ID (defaults to 8145864430)

## External Dependencies

### Python Packages
- **flask**: Web server for keep-alive endpoint
- **python-telegram-bot**: Telegram Bot API wrapper with async support
- **python-dotenv**: Environment variable management
- **telegram**: Core Telegram types and utilities
- **telethon**: Alternative Telegram client library (may be used for advanced features)

### External Services
- **Telegram Bot API**: Primary interface for all bot functionality
- **Telegram Channels**: Required channel membership verification (e.g., ActressMarvel)

### Data Files
- **shufflegram.db**: SQLite database storing all persistent data (users, posts, comments, reports)
- Database file stored in same directory as main.py