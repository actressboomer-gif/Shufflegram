# ShuffleGram Bot

## Overview

ShuffleGram is a Telegram bot (v3.0 "Group Edition") that enables users to share and discover content through a shuffle/randomization system. The bot supports group functionality, admin controls, content approval workflows, user statistics, NSFW filtering, and a 10-day content recycling mechanism. Users can upload content, earn XP, and shuffle to discover posts from other users.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Core Technology Stack
- **Runtime**: Python
- **Bot Framework**: python-telegram-bot (telegram.ext)
- **Web Server**: Flask (for keep-alive functionality)
- **Data Storage**: JSON files (file-based persistence)

### Application Components

#### 1. Telegram Bot Core
- Uses `python-telegram-bot` library with Application, CommandHandler, MessageHandler, and CallbackQueryHandler
- Supports inline keyboards and reply keyboards for user interaction
- Implements callback queries for interactive button responses

#### 2. Keep-Alive Server
- Flask web server running on port 8080
- Runs in a separate thread to prevent blocking the bot
- Provides a health check endpoint at root path
- Designed for hosting platforms that require HTTP endpoints to stay alive

#### 3. Data Persistence
- **data.json**: Stores users, posts, reports, groups, and admin lists
- **settings.json**: Configurable bot settings (referral system, upload/shuffle limits, notifications)
- Simple JSON-based storage - no database required

#### 4. Content Moderation
- NSFW keyword filtering on uploaded content
- Admin approval workflow for content
- Report system for user-flagged content
- Configurable upload and shuffle limits per user

### Key Features Architecture
- **XP System**: Users earn experience points for activity
- **Upload Tracking**: Each upload gets a unique ID (user_id + timestamp)
- **Group Support**: Bot can operate in Telegram groups
- **Channel Membership**: Required channel subscription check (ActressMarvel)
- **Admin System**: Multi-admin support stored in data file

### Configuration
- `BOT_TOKEN`: Telegram bot token (environment variable)
- `ADMIN_ID`: Primary admin user ID (environment variable, defaults to 8145864430)
- Settings are runtime-configurable via settings.json

## External Dependencies

### Required Services
- **Telegram Bot API**: Core messaging platform - requires BOT_TOKEN from @BotFather
- **Required Channel**: Users must join "ActressMarvel" channel to use the bot

### Python Packages
- `python-telegram-bot`: Telegram bot framework
- `flask`: Lightweight web server for keep-alive
- Standard library: `os`, `json`, `random`, `time`, `threading`

### Hosting Requirements
- HTTP endpoint capability (Flask provides this on port 8080)
- Environment variables support for BOT_TOKEN and ADMIN_ID
- Persistent file storage for JSON data files