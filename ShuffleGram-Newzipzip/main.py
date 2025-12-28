# 🔥 ShuffleGram v3.0 - Threaded Comments
# Author: Replit Agent x OpenAI x Amar Bhai
# Features: Start, Referral, Upload, XP, Shuffle, Like/Dislike, Threaded Comments, Save, Report, Admin Panel

import os
import sqlite3
import json
import random
import time
import asyncio
import datetime
from flask import Flask
from threading import Thread
import telegram
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton, Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

# ===== ENV SETUP =====
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", 8145864430))
DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shufflegram.db"))

# ===== FLASK KEEP-ALIVE =====
app = Flask('')

@app.route('/')
def home():
    return "ShuffleGram Running ✅"

def run():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run)
    t.daemon = True
    t.start()

# ===== DATABASE HANDLING =====
def get_db_connection():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        xp INTEGER DEFAULT 0,
        xp_today INTEGER DEFAULT 0,
        uploads TEXT DEFAULT '[]',
        liked TEXT DEFAULT '[]',
        disliked TEXT DEFAULT '[]',
        saved TEXT DEFAULT '[]',
        uploaded_at TEXT DEFAULT '[]',
        is_verified BOOLEAN DEFAULT 0,
        banned BOOLEAN DEFAULT 0,
        shuffled TEXT DEFAULT '[]',
        shuffled_count INTEGER DEFAULT 0,
        referrals INTEGER DEFAULT 0,
        ref_by TEXT,
        following TEXT DEFAULT '[]',
        followers TEXT DEFAULT '[]',
        muted_notifications TEXT DEFAULT '[]',
        anonymous_receive BOOLEAN DEFAULT 1,
        anon_conversation TEXT,
        anon_messages TEXT DEFAULT '[]',
        comment_notifications BOOLEAN DEFAULT 1,
        username TEXT DEFAULT 'Anonymous',
        alias TEXT DEFAULT NULL
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS posts (
        id TEXT PRIMARY KEY,
        file_id TEXT,
        uploader TEXT,
        likes INTEGER DEFAULT 0,
        dislikes INTEGER DEFAULT 0,
        timestamp REAL,
        saved_by TEXT DEFAULT '[]',
        reported_by TEXT DEFAULT '[]'
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS comments (
        id TEXT PRIMARY KEY,
        post_id TEXT,
        user_id TEXT,
        text TEXT,
        timestamp REAL,
        parent_comment_id TEXT DEFAULT NULL,
        created_at REAL
    )
    ''')
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    ''')
    
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN xp_today INTEGER DEFAULT 0")
    except:
        pass
    
    conn.commit()
    conn.close()

def load_settings():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT key, value FROM settings")
    rows = cursor.fetchall()
    conn.close()
    settings = {row['key']: json.loads(row['value']) for row in rows}
    if not settings:
        settings = {
            "referral_system": False,
            "upload_limit": 15,
            "shuffle_limit": 20,
            "comment_notifications": True,
            "admins": [],
            "admin_comment_alerts": False
        }
        save_settings(settings)
    return settings

def save_settings(settings):
    conn = get_db_connection()
    cursor = conn.cursor()
    for k, v in settings.items():
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (k, json.dumps(v)))
    conn.commit()
    conn.close()

def get_user_data(uid):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (uid,))
    row = cursor.fetchone()
    conn.close()
    if row:
        data = dict(row)
        for field in ['uploads', 'liked', 'disliked', 'saved', 'uploaded_at', 'shuffled', 'following', 'followers', 'muted_notifications', 'anon_messages']:
            try:
                data[field] = json.loads(data[field])
            except:
                data[field] = []
        return data
    return None

def update_user_data(uid, **kwargs):
    conn = get_db_connection()
    cursor = conn.cursor()
    fields = []
    values = []
    for k, v in kwargs.items():
        fields.append(f"{k} = ?")
        values.append(json.dumps(v) if isinstance(v, (list, dict)) else v)
    values.append(uid)
    cursor.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()

def initialize_user(uid):
    if not get_user_data(uid):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO users (id) VALUES (?)", (uid,))
        conn.commit()
        conn.close()

def is_admin(user_id):
    settings = load_settings()
    admins = settings.get('admins', [])
    return str(user_id) == str(ADMIN_ID) or str(user_id) in admins

def get_post(pid):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM posts WHERE id = ?", (pid,))
    row = cursor.fetchone()
    conn.close()
    if row:
        data = dict(row)
        for field in ['saved_by', 'reported_by']:
            try:
                data[field] = json.loads(data[field])
            except:
                data[field] = []
        return data
    return None

def create_post(pid, file_id, uploader, timestamp):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO posts (id, file_id, uploader, timestamp) VALUES (?, ?, ?, ?)", (pid, file_id, uploader, timestamp))
    conn.commit()
    conn.close()

def update_post(pid, **kwargs):
    conn = get_db_connection()
    cursor = conn.cursor()
    fields = []
    values = []
    for k, v in kwargs.items():
        fields.append(f"{k} = ?")
        values.append(json.dumps(v) if isinstance(v, (list, dict)) else v)
    values.append(pid)
    cursor.execute(f"UPDATE posts SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    conn.close()

def get_all_posts():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM posts")
    rows = cursor.fetchall()
    conn.close()
    return [row['id'] for row in rows]

def add_comment(post_id, user_id, text, parent_comment_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    comment_id = f"c_{int(time.time())}_{user_id}"
    cursor.execute(
        "INSERT INTO comments (id, post_id, user_id, text, timestamp, parent_comment_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (comment_id, post_id, user_id, text, time.time(), parent_comment_id, time.time())
    )
    conn.commit()
    conn.close()
    return comment_id

def get_comments_for_post(post_id, parent_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if parent_id:
        cursor.execute("SELECT * FROM comments WHERE post_id = ? AND parent_comment_id = ? ORDER BY created_at ASC", (post_id, parent_id))
    else:
        cursor.execute("SELECT * FROM comments WHERE post_id = ? AND parent_comment_id IS NULL ORDER BY created_at ASC", (post_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

# ===== HELPERS =====
def get_level(xp):
    return xp // 50

async def check_channel_membership(context, user_id):
    try:
        member = await context.bot.get_chat_member(chat_id="@ShuffleGram", user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except:
        return False

# ===== HANDLERS =====
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user: return
    uid = str(update.effective_user.id)
    initialize_user(uid)
    user_data = get_user_data(uid)
    settings = load_settings()

    if not await check_channel_membership(context, int(uid)):
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("📢 Join Channel", url="https://t.me/ShuffleGram")],
                                         [InlineKeyboardButton("✅ I've Joined", callback_data="check_membership")]])
        await update.effective_message.reply_text("🔒 Join our channel to use ShuffleGram!", reply_markup=keyboard)
        return

    if settings["referral_system"] and context.args:
        ref_id = context.args[0]
        if ref_id != uid and get_user_data(ref_id) and user_data and not user_data.get("ref_by"):
            update_user_data(uid, ref_by=ref_id)
            ref_data = get_user_data(ref_id)
            if ref_data:
                update_user_data(ref_id, referrals=ref_data['referrals'] + 1)

    keyboard = [[KeyboardButton("🔁 Shuffle"), KeyboardButton("📤 Upload")],
                [KeyboardButton("👤 Profile"), KeyboardButton("📌 Saved")],
                [KeyboardButton("🏆 Leaderboard"), KeyboardButton("❓ Help")]]
    if is_admin(uid): keyboard.append([KeyboardButton("⚙️ Admin Panel")])
    
    await update.effective_message.reply_text("👋 Welcome to ShuffleGram!", reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))

async def photo_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user or not update.message: return
    uid = str(update.effective_user.id)
    settings = load_settings()
    initialize_user(uid)
    user_data = get_user_data(uid)
    if not user_data: return

    # Restrict Video to Admin Only
    if update.message.video and not is_admin(uid):
        await update.message.reply_text("🚫 Only admins can upload videos. Regular users can upload photos!")
        return

    if settings.get("freefall", False) and not is_admin(uid):
        await update.message.reply_text("🚫 Freefall mode is active. Only admins can upload.")
        return

    now = time.time()
    uploaded_at = user_data.get('uploaded_at', [])
    uploaded_at = [t for t in uploaded_at if now - t < 3600]
    if len(uploaded_at) >= settings["upload_limit"] and not is_admin(uid) and not user_data.get('is_verified'):
        await update.message.reply_text("⚠️ Limit reached. Verified members have unlimited uploads!")
        return

    file_id = None
    if update.message.photo:
        file_id = update.message.photo[-1].file_id
    elif update.message.video:
        file_id = update.message.video.file_id
    
    if not file_id: return

    post_id = f"{uid}_{int(now)}"
    create_post(post_id, file_id, uid, now)
    update_user_data(uid, uploads=user_data.get('uploads', []) + [post_id], uploaded_at=uploaded_at + [now], xp=user_data.get('xp', 0) + 5, xp_today=user_data.get('xp_today', 0) + 5)
    await update.message.reply_text("✅ Uploaded!")

async def shuffle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_user: return
    uid = str(update.effective_user.id)
    initialize_user(uid)
    user_data = get_user_data(uid)
    settings = load_settings()
    if not user_data: return

    now = time.time()
    all_posts = get_all_posts()
    shuffled_list = user_data.get('shuffled', [])
    liked_list = user_data.get('liked', [])
    uploads_list = user_data.get('uploads', [])
    
    # Define "old" as posts older than 24 hours
    # Since post_id is uid_timestamp, we can't easily filter by time without get_post
    # But we have all_posts (IDs). Let's pick some random candidates and check them.
    
    # 1. New Posts: Not seen, not liked, not uploaded by user
    new_available = [p for p in all_posts if p not in shuffled_list and p not in liked_list and p not in uploads_list]
    
    # 2. Old Posts: Can be anything older than 24h, INCLUDING user's own old posts
    # We'll sample from all_posts to find old ones
    old_available = []
    sample_size = min(len(all_posts), 50)
    potential_old = random.sample(all_posts, sample_size)
    for p_id in potential_old:
        post = get_post(p_id)
        if post and (now - post['timestamp']) > 86400: # Older than 24h
            old_available.append(p_id)
    
    # Decision: 80% New, 20% Old (or if no new available, use old)
    if new_available and (random.random() < 0.8 or not old_available):
        pid = random.choice(new_available)
    elif old_available:
        pid = random.choice(old_available)
    elif new_available:
        pid = random.choice(new_available)
    else:
        # Emergency fallback to anything
        if all_posts:
            pid = random.choice(all_posts)
        else:
            await update.effective_message.reply_text("📭 No more posts.")
            return

    post = get_post(pid)
    if not post: return
    
    uploader_id = post['uploader']
    uploader_data = get_user_data(uploader_id)
    uploader_xp = uploader_data.get('xp', 0) if uploader_data else 0
    uploader_lv = get_level(uploader_xp)
    verified_mark = " ✅" if uploader_data and uploader_data.get('is_verified') else ""
    
    # Use custom username if set (via /rename), otherwise "Anonymous"
    display_name = uploader_data.get('username', 'Anonymous') if uploader_data else 'Anonymous'
    
    global_caption = settings.get('global_caption', "")
    caption_line = f"\n{global_caption}\n" if global_caption else "\n"
    
    caption = f"👤 {display_name}{verified_mark} (Lv{uploader_lv:02d}){caption_line}👍🏻 {post['likes']}  👎🏻 {post['dislikes']}"
    
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("👍🏻 Like", callback_data=f"like|{pid}"), InlineKeyboardButton("👎🏻 Dislike", callback_data=f"dislike|{pid}")],
                                     [InlineKeyboardButton("💬 Comment", callback_data=f"comment|{pid}"), InlineKeyboardButton("📌 Save", callback_data=f"save|{pid}")],
                                     [InlineKeyboardButton("🚫 Report", callback_data=f"report|{pid}"), InlineKeyboardButton("🔁 Next", callback_data="next_shuffle")]])
    if update.callback_query:
        if post.get('file_id') and post['file_id'].startswith('AgAC'): # Common prefix for photos
             await update.callback_query.message.reply_photo(post['file_id'], caption=caption, reply_markup=keyboard)
        else:
             try:
                 await update.callback_query.message.reply_video(post['file_id'], caption=caption, reply_markup=keyboard)
             except:
                 await update.callback_query.message.reply_photo(post['file_id'], caption=caption, reply_markup=keyboard)
    else:
        if post.get('file_id') and post['file_id'].startswith('AgAC'):
            await update.effective_message.reply_photo(post['file_id'], caption=caption, reply_markup=keyboard)
        else:
            try:
                await update.effective_message.reply_video(post['file_id'], caption=caption, reply_markup=keyboard)
            except:
                await update.effective_message.reply_photo(post['file_id'], caption=caption, reply_markup=keyboard)
    
    # Only track "seen" for new posts to avoid blocking old ones from reappearing
    if pid not in shuffled_list:
        update_user_data(uid, shuffled=(shuffled_list + [pid])[-1000:])

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query or not query.from_user: return
    uid = str(query.from_user.id)
    initialize_user(uid)
    user_data = get_user_data(uid)
    data = query.data
    if not user_data: return
    
    if data == "toggle_comment_alerts":
        if not is_admin(uid):
            await query.answer("❌ Admin only!", show_alert=True)
            return
        settings = load_settings()
        settings['admin_comment_alerts'] = not settings.get('admin_comment_alerts', False)
        save_settings(settings)
        status = "ON" if settings['admin_comment_alerts'] else "OFF"
        await query.answer(f"Global Comment Notifications: {status} ✅")
        # Update the message to show new status
        await admin_panel(update, context)
        return
    
    await query.answer()

    if data.startswith("view_saved|"):
        try:
            offset = int(data.split("|")[1])
            await view_saved(update, context, offset=offset)
        except:
            pass
        return

    elif action == "toggle_global_comments":
        current = user_data.get('global_comments', 1)
        new_val = 0 if current else 1
        update_user_data(uid, global_comments=new_val)
        status = "🔔 ON" if new_val else "🔕 OFF"
        await query.answer(f"Global Comments: {status}")
        
        # Refresh Profile message
        xp = user_data.get('xp', 0)
        lv = get_level(xp)
        verified = "✅ Verified" if user_data.get('is_verified') else "❌ Unverified"
        notifs = "🔔 On" if user_data.get('comment_notifications', 1) else "🔕 Off"
        g_status = "🔔 ON" if new_val else "🔕 OFF"
        display_name = user_data.get('username', 'Anonymous')
        msg = (f"👤 {display_name} (Lv{lv:02d})\n\n"
               f"⭐ XP: {xp}\n"
               f"🏆 Level: {lv}\n"
               f"🛡️ Status: {verified}\n"
               f"💬 Post Notifs: {notifs}\n"
               f"🌍 Global Comments: {g_status}\n"
               f"📊 Stats: {len(user_data.get('uploads', []))} Uploads")
        kb = [[InlineKeyboardButton("🔔 Toggle Post Notifs", callback_data="toggle_notifs")],
              [InlineKeyboardButton(f"🌍 Global Comments: {g_status}", callback_data="toggle_global_comments")]]
        await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(kb))
        return

    if data == "next_shuffle":
        await shuffle(update, context)
        return
    
    if "|" in data:
        parts = data.split("|")
        action = parts[0]
        pid = parts[1]
        post = get_post(pid)
        if not post: 
            await query.answer("⚠️ Post not found or deleted.")
            return

        if action.startswith("reply_comment_"):
            comment_id = action.replace("reply_comment_", "")
            context.user_data['commenting_on'] = pid
            context.user_data['reply_to_comment'] = comment_id
            await query.message.reply_text("💬 Reply to comment below")
            return

        if action == "like":
            if pid in user_data.get('liked', []):
                await query.answer("⚠️ You already liked this!")
                return
            new_likes = post['likes'] + 1
            update_post(pid, likes=new_likes)
            update_user_data(uid, liked=user_data.get('liked', []) + [pid], xp=user_data.get('xp', 0) + 2, xp_today=user_data.get('xp_today', 0) + 2)
            settings = load_settings()
            global_caption = settings.get('global_caption', "")
            caption_line = f"\n{global_caption}\n" if global_caption else "\n"
            
            uploader_id = post['uploader']
            uploader_data = get_user_data(uploader_id)
            uploader_xp = uploader_data.get('xp', 0) if uploader_data else 0
            uploader_lv = get_level(uploader_xp)
            verified_mark = " ✅" if uploader_data and uploader_data.get('is_verified') else ""
            display_name = uploader_data.get('username', 'Anonymous') if uploader_data else 'Anonymous'
            new_caption = f"👤 {display_name}{verified_mark} (Lv{uploader_lv:02d}){caption_line}👍🏻 {new_likes}  👎🏻 {post['dislikes']}"
            await query.edit_message_caption(caption=new_caption, reply_markup=query.message.reply_markup)
            await query.answer("👍🏻 Liked!")
        elif action == "dislike":
            if pid in user_data.get('disliked', []):
                await query.answer("⚠️ You already disliked this!")
                return
            new_dislikes = post['dislikes'] + 1
            update_post(pid, dislikes=new_dislikes)
            update_user_data(uid, disliked=user_data.get('disliked', []) + [pid], xp=user_data.get('xp', 0) + 2, xp_today=user_data.get('xp_today', 0) + 2)
            settings = load_settings()
            global_caption = settings.get('global_caption', "")
            caption_line = f"\n{global_caption}\n" if global_caption else "\n"
            
            uploader_id = post['uploader']
            uploader_data = get_user_data(uploader_id)
            uploader_xp = uploader_data.get('xp', 0) if uploader_data else 0
            uploader_lv = get_level(uploader_xp)
            verified_mark = " ✅" if uploader_data and uploader_data.get('is_verified') else ""
            display_name = uploader_data.get('username', 'Anonymous') if uploader_data else 'Anonymous'
            new_caption = f"👤 {display_name}{verified_mark} (Lv{uploader_lv:02d}){caption_line}👍🏻 {post['likes']}  👎🏻 {new_dislikes}"
            await query.edit_message_caption(caption=new_caption, reply_markup=query.message.reply_markup)
            await query.answer("👎🏻 Disliked!")
        elif action == "save":
            saved_list = user_data.get('saved', [])
            if pid not in saved_list:
                update_user_data(uid, saved=saved_list + [pid])
                await query.answer("✅ Post saved to your collection!", show_alert=True)
            else:
                await query.answer("⚠️ You've already saved this post!", show_alert=True)
        elif action == "comment":
            context.user_data['commenting_on'] = pid
            context.user_data['reply_to_comment'] = None
            await query.message.reply_text("💬 Comment your message below")
            await query.answer()
        elif action == "report":
            if is_admin(uid):
                conn = get_db_connection()
                conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
                conn.execute("DELETE FROM comments WHERE post_id = ?", (pid,))
                conn.commit()
                conn.close()
                await query.answer("Post deleted ✅", show_alert=True)
                await query.message.delete()
            else:
                reported_by = post.get('reported_by', [])
                if uid not in reported_by:
                    rep_by = reported_by + [uid]
                    update_post(pid, reported_by=rep_by)
                    await query.answer("reported ✅", show_alert=True)
                else:
                    await query.answer("⚠️ You've already reported this!")
        return

    if data == "set_upload_limit":
        context.user_data['setting_upload_limit'] = True
        await query.message.reply_text("Enter the new hourly upload limit:")
        return

    if data == "set_shuffle_limit":
        context.user_data['setting_shuffle_limit'] = True
        await query.message.reply_text("Enter the new hourly shuffle limit:")
        return
    
    if data == "set_global_caption":
        context.user_data['setting_global_caption'] = True
        await query.message.reply_text("Send the caption you want to see on all posts:")
        return

    if data == "remove_global_caption":
        settings = load_settings()
        settings['global_caption'] = ""
        save_settings(settings)
        await query.answer("Global caption removed! ✅")
        await query.message.edit_text("⚙️ **Admin Panel**\nGlobal caption has been removed! ✅", reply_markup=query.message.reply_markup)
        return

    if data == "check_membership":
        if await check_channel_membership(context, int(uid)):
            await query.edit_message_text("✅ Membership verified!")
            await start(update, context)
        else:
            await query.answer("❌ Join the channel first!", show_alert=True)
        return

    if data == "leaderboard_today":
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, xp_today FROM users WHERE xp_today > 0 ORDER BY xp_today DESC LIMIT 10")
        rows = cursor.fetchall()
        conn.close()
        
        text = "📅 **Today's Top 10 Users (XP gained today):**\n\n"
        for i, row in enumerate(rows, 1):
            user = get_user_data(row['id'])
            if user:
                username = user.get('username', 'Anonymous')
                alias = user.get('alias')
                alias_str = f" (@{alias})" if alias else ""
                text += f"{i}. {username}{alias_str} — +{row['xp_today']} XP today\n"
            else:
                text += f"{i}. User {row['id']} — +{row['xp_today']} XP today\n"
        await query.edit_message_text(text, parse_mode='Markdown')
        return
    
    if data == "leaderboard_alltime":
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id, xp FROM users ORDER BY xp DESC LIMIT 10")
        rows = cursor.fetchall()
        conn.close()
        
        text = "⭐ **All Time Top 10 XP Gainers:**\n\n"
        for i, row in enumerate(rows, 1):
            user = get_user_data(row['id'])
            lv = get_level(row['xp'])
            if user:
                username = user.get('username', 'Anonymous')
                alias = user.get('alias')
                alias_str = f" (@{alias})" if alias else ""
                text += f"{i}. {username}{alias_str} — {row['xp']} XP (Lv{lv:02d})\n"
            else:
                text += f"{i}. User {row['id']} — {row['xp']} XP (Lv{lv:02d})\n"
        await query.edit_message_text(text, parse_mode='Markdown')
        return
    
    if data == "broadcast_mode":
        context.user_data['broadcasting'] = True
        await query.message.reply_text("📢 Send the message you want to broadcast to all users:")
        return
    
    if "|" in data:
        parts = data.split("|")
        action = parts[0]
        pid = parts[1]
        post = get_post(pid)
        if not post: return

        if action.startswith("reply_comment_"):
            comment_id = action.replace("reply_comment_", "")
            context.user_data['commenting_on'] = pid
            context.user_data['reply_to_comment'] = comment_id
            await query.message.reply_text("💬 Reply to comment below")
            return

        if action == "like" and pid not in user_data.get('liked', []):
            new_likes = post['likes'] + 1
            update_post(pid, likes=new_likes)
            update_user_data(uid, liked=user_data.get('liked', []) + [pid], xp=user_data.get('xp', 0) + 2, xp_today=user_data.get('xp_today', 0) + 2)
            settings = load_settings()
            global_caption = settings.get('global_caption', "")
            caption_line = f"\n{global_caption}\n" if global_caption else "\n"
            
            uploader_id = post['uploader']
            uploader_data = get_user_data(uploader_id)
            uploader_xp = uploader_data.get('xp', 0) if uploader_data else 0
            uploader_lv = get_level(uploader_xp)
            verified_mark = " ✅" if uploader_data and uploader_data.get('is_verified') else ""
            new_caption = f"👤 Anonymous{verified_mark} (Lv{uploader_lv:02d}){caption_line}👍🏻 {new_likes}  👎🏻 {post['dislikes']}"
            await query.edit_message_caption(caption=new_caption, reply_markup=query.message.reply_markup)
        elif action == "dislike" and pid not in user_data.get('disliked', []):
            new_dislikes = post['dislikes'] + 1
            update_post(pid, dislikes=new_dislikes)
            update_user_data(uid, disliked=user_data.get('disliked', []) + [pid], xp=user_data.get('xp', 0) + 2, xp_today=user_data.get('xp_today', 0) + 2)
            settings = load_settings()
            global_caption = settings.get('global_caption', "")
            caption_line = f"\n{global_caption}\n" if global_caption else "\n"
            
            uploader_id = post['uploader']
            uploader_data = get_user_data(uploader_id)
            uploader_xp = uploader_data.get('xp', 0) if uploader_data else 0
            uploader_lv = get_level(uploader_xp)
            verified_mark = " ✅" if uploader_data and uploader_data.get('is_verified') else ""
            new_caption = f"👤 Anonymous{verified_mark} (Lv{uploader_lv:02d}){caption_line}👍🏻 {post['likes']}  👎🏻 {new_dislikes}"
            await query.edit_message_caption(caption=new_caption, reply_markup=query.message.reply_markup)
        elif action == "save":
            saved_list = user_data.get('saved', [])
            if pid not in saved_list:
                update_user_data(uid, saved=saved_list + [pid])
                await query.answer("✅ Post saved to your collection!", show_alert=True)
            else:
                await query.answer("⚠️ You've already saved this post!", show_alert=True)
        elif action == "comment":
            context.user_data['commenting_on'] = pid
            context.user_data['reply_to_comment'] = None
            await query.message.reply_text("💬 Comment your message below")
        elif action.startswith("reply_comment_"):
            # This block was redundant or misplaced, moved to top of | handler
            pass
        elif action == "report":
            if is_admin(uid):
                conn = get_db_connection()
                conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
                conn.execute("DELETE FROM comments WHERE post_id = ?", (pid,))
                conn.commit()
                conn.close()
                await query.answer("Post deleted ✅", show_alert=True)
                await query.message.delete()
            else:
                reported_by = post.get('reported_by', [])
                if uid not in reported_by:
                    rep_by = reported_by + [uid]
                    update_post(pid, reported_by=rep_by)
                    await query.answer("reported ✅", show_alert=True)
        elif action == "admin_ignore":
            update_post(pid, reported_by=[])
            await query.answer("ignored!")
            await query.message.delete()
        elif action == "admin_delete":
            conn = get_db_connection()
            conn.execute("DELETE FROM posts WHERE id = ?", (pid,))
            conn.execute("DELETE FROM comments WHERE post_id = ?", (pid,))
            conn.commit()
            conn.close()
            await query.answer("deleted ✅")
            await query.message.delete()
        elif action == "admin_ban":
            uploader = post['uploader']
            update_user_data(uploader, banned=1)
            conn = get_db_connection()
            conn.execute("DELETE FROM posts WHERE uploader = ?", (uploader,))
            conn.execute("DELETE FROM comments WHERE user_id = ?", (uploader,))
            conn.commit()
            conn.close()
            await query.answer("User banned & posts removed")
            await query.message.delete()

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text: return
    text = update.message.text
    uid = str(update.effective_user.id)
    initialize_user(uid)
    user_data = get_user_data(uid)
    
    if context.user_data.get('setting_upload_limit'):
        try:
            new_limit = int(text)
            settings = load_settings()
            settings['upload_limit'] = new_limit
            save_settings(settings)
            context.user_data['setting_upload_limit'] = False
            await update.message.reply_text(f"✅ Hourly upload limit updated to: {new_limit}")
        except ValueError:
            await update.message.reply_text("❌ Please enter a valid number.")
        return

    if context.user_data.get('setting_shuffle_limit'):
        try:
            new_limit = int(text)
            settings = load_settings()
            settings['shuffle_limit'] = new_limit
            save_settings(settings)
            context.user_data['setting_shuffle_limit'] = False
            await update.message.reply_text(f"✅ Hourly shuffle limit updated to: {new_limit}")
        except ValueError:
            await update.message.reply_text("❌ Please enter a valid number.")
        return

    if context.user_data.get('setting_global_caption'):
        settings = load_settings()
        settings['global_caption'] = text
        save_settings(settings)
        context.user_data['setting_global_caption'] = False
        await update.message.reply_text(f"✅ Global caption set to: {text}")
        return

    if context.user_data.get('broadcasting'):
        if not is_admin(uid):
            context.user_data['broadcasting'] = False
            await update.message.reply_text("❌ Unauthorized!")
            return
        context.user_data['broadcasting'] = False
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE banned = 0")
        users = cursor.fetchall()
        conn.close()
        
        sent_count = 0
        for user_row in users:
            try:
                await context.bot.send_message(chat_id=int(user_row['id']), text=f"📢 **Broadcast Message:**\n\n{text}")
                sent_count += 1
            except:
                pass
        await update.message.reply_text(f"✅ Broadcast sent to {sent_count} users!")
        return
    
    if text.startswith('/'):
        context.user_data.pop('commenting_on', None)
        context.user_data.pop('reply_to_comment', None)
        context.user_data.pop('setting_upload_limit', None)
        context.user_data.pop('setting_shuffle_limit', None)
        context.user_data.pop('setting_global_caption', None)
        context.user_data.pop('broadcasting', None)
        return

    if 'commenting_on' in context.user_data:
        pid = context.user_data.pop('commenting_on')
        reply_to_id = context.user_data.pop('reply_to_comment', None)
        post = get_post(pid)
        if post:
            comment_id = add_comment(pid, uid, text, reply_to_id)
            update_user_data(uid, xp=user_data.get('xp', 0) + 10, xp_today=user_data.get('xp_today', 0) + 10)
            await update.message.reply_text("comment done+10xp ✅", reply_markup=ReplyKeyboardMarkup([[KeyboardButton("🔁 Shuffle"), KeyboardButton("📤 Upload")], [KeyboardButton("👤 Profile"), KeyboardButton("📌 Saved")], [KeyboardButton("🏆 Leaderboard"), KeyboardButton("❓ Help")]], resize_keyboard=True))
            
            if reply_to_id:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT user_id FROM comments WHERE id = ?", (reply_to_id,))
                reply_to_row = cursor.fetchone()
                conn.close()
                if reply_to_row:
                    target_uid = reply_to_row['user_id']
                    target_data = get_user_data(target_uid)
                    if target_uid != uid and target_data and target_data.get('comment_notifications', 1):
                        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Reply", callback_data=f"reply_comment_{comment_id}|{pid}")]])
                        try:
                            await context.bot.send_photo(
                                chat_id=int(target_uid),
                                photo=post['file_id'],
                                caption=f"💬 New reply to your comment:\n\"{text}\"",
                                reply_markup=keyboard
                            )
                        except: pass
            else:
                owner_id = post['uploader']
                owner_data = get_user_data(owner_id)
                if owner_id != uid and owner_data and owner_data.get('comment_notifications', 1):
                    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Reply", callback_data=f"reply_comment_{comment_id}|{pid}")]])
                    try:
                        await context.bot.send_photo(
                            chat_id=int(owner_id),
                            photo=post['file_id'],
                            caption=f"💬 New comment on your post:\n\"{text}\"",
                            reply_markup=keyboard
                        )
                    except: pass
                
                # Global Comments Notification for all users
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM users")
                all_uids = [r['id'] for r in cursor.fetchall()]
                conn.close()
                
                for target_user_id in all_uids:
                    # Don't notify the commenter or the post owner (already notified)
                    if str(target_user_id) == str(uid) or str(target_user_id) == str(owner_id):
                        continue
                    
                    target_user_data = get_user_data(target_user_id)
                    if target_user_data and target_user_data.get('global_comments', 1):
                        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Reply", callback_data=f"reply_comment_{comment_id}|{pid}")]])
                        try:
                            await context.bot.send_photo(
                                chat_id=int(target_user_id),
                                photo=post['file_id'],
                                caption=f"💬 New global comment:\n\"{text}\"",
                                reply_markup=keyboard
                            )
                        except: pass
                
                settings = load_settings()
                if settings.get('admin_comment_alerts'):
                    commenter = get_user_data(uid)
                    comment_user_info = "Anonymous"
                    if commenter:
                        username = commenter.get('username', 'Anonymous')
                        alias = commenter.get('alias')
                        comment_user_info = f"{username} (@{alias})" if alias else username
                    
                    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Reply", callback_data=f"reply_comment_{comment_id}|{pid}")]])
                    try:
                        await context.bot.send_photo(
                            chat_id=int(ADMIN_ID),
                            photo=post['file_id'],
                            caption=f"💬 New comment by {comment_user_info}:\n\"{text}\"",
                            reply_markup=keyboard
                        )
                    except: pass
        return

    if text == "🔁 Shuffle":
        await shuffle(update, context)
    elif text == "📤 Upload":
        await update.message.reply_text("📸 Send me a photo to upload!")
    elif text == "👤 Profile":
        if user_data:
            xp = user_data.get('xp', 0)
            lv = get_level(xp)
            verified = "✅ Verified" if user_data.get('is_verified') else "❌ Unverified"
            notifs = "🔔 On" if user_data.get('comment_notifications', 1) else "🔕 Off"
            g_notifs = "🔔 ON" if user_data.get('global_comments', 1) else "🔕 OFF"
            display_name = user_data.get('username', 'Anonymous')
            msg = (f"👤 {display_name} (Lv{lv:02d})\n\n"
                   f"⭐ XP: {xp}\n"
                   f"🏆 Level: {lv}\n"
                   f"🛡️ Status: {verified}\n"
                   f"💬 Post Notifs: {notifs}\n"
                   f"🌍 Global Comments: {g_notifs}\n"
                   f"📊 Stats: {len(user_data.get('uploads', []))} Uploads")
            
            kb = [[InlineKeyboardButton("🔔 Toggle Post Notifs", callback_data="toggle_notifs")],
                  [InlineKeyboardButton(f"🌍 Global Comments: {g_notifs}", callback_data="toggle_global_comments")]]
            await update.message.reply_text(msg, reply_markup=InlineKeyboardMarkup(kb))
    elif text == "📌 Saved":
        await view_saved(update, context)
    elif text == "❓ Help":
        await help_command(update, context)

async def ban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    target_id = None
    
    if context.args:
        target_id = context.args[0]
    elif update.message.reply_to_message:
        reply = update.message.reply_to_message
        if reply.photo or reply.video:
            file_id = reply.photo[-1].file_id if reply.photo else reply.video.file_id
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT uploader FROM posts WHERE file_id = ?", (file_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                target_id = row['uploader']
    
    if target_id:
        update_user_data(target_id, banned=1)
        conn = get_db_connection()
        conn.execute("DELETE FROM posts WHERE uploader = ?", (target_id,))
        conn.execute("DELETE FROM comments WHERE user_id = ?", (target_id,))
        conn.commit()
        conn.close()
        await update.message.reply_text(f"✅ User {target_id} banned and all posts removed.")
    else:
        await update.message.reply_text("❌ Could not identify user. Use: /ban <userid> or reply to their post.")

async def unban_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    target_id = None
    
    if context.args:
        target_id = context.args[0]
    elif update.message.reply_to_message:
        reply = update.message.reply_to_message
        if reply.photo or reply.video:
            file_id = reply.photo[-1].file_id if reply.photo else reply.video.file_id
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT uploader FROM posts WHERE file_id = ?", (file_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                target_id = row['uploader']
    
    if target_id:
        update_user_data(target_id, banned=0)
        await update.message.reply_text(f"✅ User {target_id} unbanned.")
    else:
        await update.message.reply_text("❌ Could not identify user. Use: /unban <userid> or reply to their post.")

async def rename_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    
    target_id = None
    new_name = None
    
    if len(context.args) >= 2:
        target_id = context.args[0]
        new_name = " ".join(context.args[1:])
    elif update.message.reply_to_message:
        # If admin replies to a post or notification with /rename <new_name>
        reply = update.message.reply_to_message
        if context.args:
            new_name = " ".join(context.args)
            
            # Identify target_id from reply
            if reply.photo or reply.video:
                # Use file_unique_id for more stable lookup
                file_id = reply.photo[-1].file_id if reply.photo else reply.video.file_id
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute("SELECT uploader FROM posts WHERE file_id = ?", (file_id,))
                row = cursor.fetchone()
                if not row and reply.photo:
                    # Try other sizes if necessary
                    for p in reply.photo:
                        cursor.execute("SELECT uploader FROM posts WHERE file_id = ?", (p.file_id,))
                        row = cursor.fetchone()
                        if row: break
                conn.close()
                if row:
                    target_id = row['uploader']
            elif reply.reply_markup and reply.reply_markup.inline_keyboard:
                for row in reply.reply_markup.inline_keyboard:
                    for button in row:
                        if button.callback_data and "reply_comment_" in button.callback_data:
                            parts = button.callback_data.split("|")
                            comment_id_part = parts[0].replace("reply_comment_", "")
                            conn = get_db_connection()
                            cursor = conn.cursor()
                            cursor.execute("SELECT user_id FROM comments WHERE id = ?", (comment_id_part,))
                            crow = cursor.fetchone()
                            conn.close()
                            if crow:
                                target_id = crow['user_id']
                            break
    
    if not target_id or not new_name:
        await update.message.reply_text("❌ Use: /rename <userid> <name> OR reply to a post/notification with /rename <name>")
        return
    
    user_data = get_user_data(target_id)
    if not user_data:
        # If user not in DB, initialize them
        initialize_user(target_id)
    
    update_user_data(target_id, username=new_name)
    await update.message.reply_text(f"✅ User `{target_id}` renamed to `{new_name}`. Their posts will now show this name!")

async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    
    now = time.time()
    day_ago = now - 86400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Total posts
    cursor.execute("SELECT COUNT(*) FROM posts")
    total_posts = cursor.fetchone()[0]
    
    # 2. Pics/Videos sent in 24h (Uploads)
    cursor.execute("SELECT COUNT(*) FROM posts WHERE timestamp > ?", (day_ago,))
    uploads_24h = cursor.fetchone()[0]
    
    # 3. Users who uploaded in 24h
    cursor.execute("SELECT COUNT(DISTINCT uploader) FROM posts WHERE timestamp > ?", (day_ago,))
    uploaders_24h = cursor.fetchone()[0]
    
    # 4. Total Shuffles today (approx via xp_today/shuffled count)
    # Since we don't have a shuffle log table, we use xp_today > 0 as a proxy for active users
    cursor.execute("SELECT COUNT(*) FROM users WHERE xp_today > 0")
    active_users_today = cursor.fetchone()[0]
    
    # 5. Total Users
    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]
    
    conn.close()
    
    stats_text = (
        "📊 **ShuffleGram Admin Stats (24h)**\n\n"
        f"📸 **New Posts (24h):** {uploads_24h}\n"
        f"👥 **Active Uploaders (24h):** {uploaders_24h}\n"
        f"🔄 **Active Users (24h):** {active_users_today}\n"
        f"📦 **Total Posts available:** {total_posts}\n"
        f"👤 **Total Registered Users:** {total_users}\n"
    )
    
    await update.message.reply_text(stats_text, parse_mode='Markdown')

async def get_uploader_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    
    target_id = None
    if update.message.reply_to_message:
        reply = update.message.reply_to_message
        # Case 1: Reply to a Photo/Video post
        if reply.photo or reply.video:
            file_id = reply.photo[-1].file_id if reply.photo else reply.video.file_id
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT uploader FROM posts WHERE file_id = ?", (file_id,))
            row = cursor.fetchone()
            conn.close()
            if row:
                target_id = row['uploader']
        
        # Case 2: Reply to a Text notification (comment alerts)
        elif reply.text:
            # We check if there's a keyboard with a reply button to get the pid
            # and from the notification context we know the commenter ID
            # In text_handler, when sending alerts, we use the commenting_on pid
            # For simplicity, we can look at the callback data if it exists
            if reply.reply_markup and reply.reply_markup.inline_keyboard:
                for row in reply.reply_markup.inline_keyboard:
                    for button in row:
                        if button.callback_data and "reply_comment_" in button.callback_data:
                            # format is reply_comment_commentid|pid
                            parts = button.callback_data.split("|")
                            if len(parts) > 0:
                                comment_id_part = parts[0].replace("reply_comment_", "")
                                conn = get_db_connection()
                                cursor = conn.cursor()
                                cursor.execute("SELECT user_id FROM comments WHERE id = ?", (comment_id_part,))
                                crow = cursor.fetchone()
                                conn.close()
                                if crow:
                                    target_id = crow['user_id']
                            break

    if not target_id:
        await update.message.reply_text("❌ Reply to a post or comment notification to get uploader/commenter ID.")
        return

    user_data = get_user_data(target_id)
    lv = get_level(user_data.get('xp', 0)) if user_data else 0
    
    # Try to get real Telegram data
    try:
        chat = await context.bot.get_chat(int(target_id))
        name = f"{chat.first_name} {chat.last_name or ''}".strip()
        username = f"@{chat.username}" if chat.username else "No Username"
    except:
        name = user_data.get('username', 'Unknown') if user_data else 'Unknown'
        username = f"@{user_data.get('alias')}" if user_data and user_data.get('alias') else "Unknown"

    text = (
        "👤 **Uploader Details**\n\n"
        f"🆔 **User ID:** `{target_id}`\n"
        f"📛 **Name:** {name}\n"
        f"🔗 **Username:** {username}\n"
        f"⭐ **XP:** {user_data.get('xp', 0) if user_data else 0} (Lv{lv:02d})\n"
        f"📊 **Total Uploads:** {len(user_data.get('uploads', [])) if user_data else 0}\n"
    )
    await update.message.reply_text(text, parse_mode='Markdown')

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    settings = load_settings()
    global_notifs = "🔔 ON" if settings.get('admin_comment_alerts') else "🔕 OFF"
    
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Statistics", callback_data="admin_stats")],
        [InlineKeyboardButton(f"Global Comments: {global_notifs}", callback_data="toggle_comment_alerts")],
        [InlineKeyboardButton("🔧 Settings", callback_data="admin_settings")],
        [InlineKeyboardButton("📢 Broadcast", callback_data="broadcast_mode")],
        [InlineKeyboardButton("📝 Add Global Caption", callback_data="set_global_caption")],
        [InlineKeyboardButton("🗑️ Remove Global Caption", callback_data="remove_global_caption")]
    ])
    
    text = "⚙️ **Admin Panel**\n\nManage bot settings and view statistics below."
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=keyboard, parse_mode='Markdown')
    else:
        await update.effective_message.reply_text(text, reply_markup=keyboard, parse_mode='Markdown')

async def view_saved(update: Update, context: ContextTypes.DEFAULT_TYPE, offset: int = 0):
    uid = str(update.effective_user.id)
    user_data = get_user_data(uid)
    if not user_data or not user_data.get('saved'):
        await update.effective_message.reply_text("📌 Your saved collection is empty.")
        return
    
    saved_posts = user_data.get('saved', [])
    limit = 10
    total = len(saved_posts)
    current_batch = saved_posts[offset:offset+limit]
    
    if not current_batch:
        await update.effective_message.reply_text("🏁 End of saved collection.")
        return

    # If it's a "Show More" request, use the callback query message to reply
    msg_target = update.callback_query.message if update.callback_query else update.effective_message
    
    if offset == 0:
        await msg_target.reply_text(f"📌 Your saved posts ({total} total):")
    
    for i, post_id in enumerate(current_batch):
        post = get_post(post_id)
        if not post:
            continue
            
        is_last_in_batch = (i == len(current_batch) - 1)
        has_more = (offset + limit < total)
        
        reply_markup = None
        if is_last_in_batch and has_more:
            reply_markup = InlineKeyboardMarkup([[InlineKeyboardButton("➡️ Show More", callback_data=f"view_saved|{offset+limit}")]])
        
        try:
            if post.get('file_id') and post['file_id'].startswith('AgAC'):
                await msg_target.reply_photo(post['file_id'], reply_markup=reply_markup)
            else:
                await msg_target.reply_video(post['file_id'], reply_markup=reply_markup)
        except:
            pass

async def verify_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if context.args:
        target_id = context.args[0]
        update_user_data(target_id, is_verified=1)
        await update.message.reply_text(f"✅ User {target_id} has been verified.")

async def unverify_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if context.args:
        target_id = context.args[0]
        update_user_data(target_id, is_verified=0)
        await update.message.reply_text(f"❌ User {target_id} verification removed.")

async def set_upload_limit_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if context.args:
        try:
            limit = int(context.args[0])
            settings = load_settings()
            settings['upload_limit'] = limit
            save_settings(settings)
            await update.message.reply_text(f"✅ Hourly upload limit set to {limit}.")
        except ValueError:
            await update.message.reply_text("❌ Please provide a valid number.")

async def freefall_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    if context.args:
        mode = context.args[0].lower()
        settings = load_settings()
        if mode == "on":
            settings['freefall'] = True
            save_settings(settings)
            await update.message.reply_text("🚀 Freefall mode ON: Only admins can upload.")
        elif mode == "off":
            settings['freefall'] = False
            save_settings(settings)
            await update.message.reply_text("✅ Freefall mode OFF: Everyone can upload.")

async def admin_leaderboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id): return
    conn = get_db_connection()
    cursor = conn.cursor()
    # Sort by xp_today to get the users who gained the most XP in the last 24 hours
    cursor.execute("SELECT id, xp, xp_today FROM users WHERE xp_today > 0 ORDER BY xp_today DESC LIMIT 10")
    rows = cursor.fetchall()
    conn.close()
    
    text = "📊 **Admin Leaderboard (Top 10 - Last 24h):**\n\n"
    for i, row in enumerate(rows, 1):
        uid = row['id']
        lv = get_level(row['xp'])
        
        # Try to get the real name and username from Telegram if possible
        try:
            chat = await context.bot.get_chat(int(uid))
            name = chat.first_name
            if chat.last_name:
                name += f" {chat.last_name}"
            username = f" (@{chat.username})" if chat.username else ""
        except:
            # Fallback to database stored data if Telegram fetch fails
            user_data = get_user_data(uid)
            if user_data:
                name = user_data.get('username', 'Anonymous')
                alias = user_data.get('alias')
                username = f" (@{alias})" if alias else ""
            else:
                name = "Unknown"
                username = ""
        
        text += f"{i}. {name}{username} - `{uid}` - {row['xp']} (lv {lv:02d}) - {row['xp_today']} today\n"
    
    if not rows:
        text += "No XP gained today yet."
        
    await update.message.reply_text(text, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = """
🚀 **ShuffleGram v3.0 Help**

**Main Commands:**
🔁 **Shuffle** - Discover random content
📤 **Upload** - Share your own photos
👤 **Profile** - Check your XP, Level, and Stats
📌 **Saved** - View your saved posts
🏆 **Leaderboard** - See top users
❓ **Help** - Show this help menu

**Admin Commands:**
/verify <id> - Verify a user (unlimited uploads)
/unverify <id> - Remove verification
/uploadlimit <num> - Set hourly upload limit
/freefall <on/off> - Toggle global upload restriction
/adminlb - Detailed admin leaderboard
/ban <id> - Ban a user
/unban <id> - Unban a user
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pass

if __name__ == '__main__':
    init_db()
    keep_alive()
    app_builder = Application.builder().token(BOT_TOKEN)
    application = app_builder.build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("ban", ban_user))
    application.add_handler(CommandHandler("unban", unban_user))
    application.add_handler(CommandHandler("verify", verify_user))
    application.add_handler(CommandHandler("unverify", unverify_user))
    application.add_handler(CommandHandler("uploadlimit", set_upload_limit_cmd))
    application.add_handler(CommandHandler("freefall", freefall_cmd))
    application.add_handler(CommandHandler("adminlb", admin_leaderboard))
    application.add_handler(CommandHandler("stats", admin_stats))
    application.add_handler(CommandHandler("id", get_uploader_id))
    application.add_handler(CommandHandler("rename", rename_user))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.PHOTO | filters.VIDEO, photo_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_error_handler(error_handler)
    
    print("🔥 ShuffleGram Bot Started!")
    application.run_polling(drop_pending_updates=False)
