#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Complete Admin Bot with Auto ID Detection
Telegram Bot with full admin features
"""

import telebot
import time
import logging
import json
import os
import sys
from datetime import datetime, timedelta
from collections import defaultdict
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ======================
# CONFIGURATION
# ======================
BOT_TOKEN = "8432460984:AAFLPiFENqU55HdeyWmo3Bh8iaCKRfhueJg"

# এডমিন আইডি - শুরুতে খালি রাখুন, প্রথম ব্যবহারকারী নিজেই এডমিন হবে
ADMIN_ID = None
ADMIN_IDS = []  # একাধিক এডমিন সাপোর্ট

# File paths
USERS_FILE = "users.json"
STATS_FILE = "stats.json"
BROADCAST_FILE = "broadcast.json"
SETTINGS_FILE = "settings.json"
LOG_FILE = "bot.log"
ADMIN_FILE = "admin.json"  # এডমিন আইডি সংরক্ষণের জন্য

# ======================
# SETUP LOGGING
# ======================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Initialize bot
bot = telebot.TeleBot(BOT_TOKEN)

# ======================
# DATA MANAGEMENT CLASS
# ======================
class DataManager:
    def __init__(self):
        self.users = self.load_data(USERS_FILE, {})
        self.stats = self.load_data(STATS_FILE, {
            "total_messages": 0,
            "total_users": 0,
            "daily_messages": {},
            "commands_used": {},
            "bot_start_time": datetime.now().isoformat()
        })
        self.broadcast_queue = self.load_data(BROADCAST_FILE, [])
        self.settings = self.load_data(SETTINGS_FILE, {
            "welcome_message": True,
            "maintenance_mode": False,
            "blocked_users": []
        })
        self.admins = self.load_data(ADMIN_FILE, [])  # সংরক্ষিত এডমিন লিস্ট
        self.blocked_users = set(self.settings.get("blocked_users", []))
        
    def load_data(self, filename, default):
        try:
            if os.path.exists(filename):
                with open(filename, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading {filename}: {e}")
        return default
    
    def save_data(self, filename, data):
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Error saving {filename}: {e}")
    
    def save_all(self):
        self.save_data(USERS_FILE, self.users)
        self.save_data(STATS_FILE, self.stats)
        self.save_data(BROADCAST_FILE, self.broadcast_queue)
        self.settings["blocked_users"] = list(self.blocked_users)
        self.save_data(SETTINGS_FILE, self.settings)
        self.save_data(ADMIN_FILE, self.admins)

data_manager = DataManager()

# ======================
# অটো এডমিন সেটআপ
# ======================
def setup_admin(message):
    """প্রথম ব্যবহারকারীকে এডমিন হিসেবে সেটআপ করে"""
    global ADMIN_ID, ADMIN_IDS
    
    user_id = message.from_user.id
    
    # যদি কোন এডমিন না থাকে, এই ইউজারকে এডমিন বানাও
    if not data_manager.admins:
        data_manager.admins.append(user_id)
        data_manager.save_all()
        ADMIN_ID = user_id
        ADMIN_IDS = data_manager.admins
        logger.info(f"✅ First admin set: {user_id}")
        
        # এডমিনকে জানাও
        bot.send_message(
            user_id,
            "👑 **Congratulations!**\n\nYou are now the **ADMIN** of this bot.\n\nUse /admin to access admin panel.",
            parse_mode="Markdown"
        )
        return True
    
    # ইতিমধ্যে এডমিন কিনা চেক করো
    return user_id in data_manager.admins

def is_admin(user_id):
    """চেক করে ইউজার এডমিন কিনা"""
    return user_id in data_manager.admins

# ======================
# USER TRACKING
# ======================
def track_user(message):
    """Track user activity"""
    try:
        user_id = str(message.from_user.id)
        today = datetime.now().strftime("%Y-%m-%d")
        
        if user_id not in data_manager.users:
            data_manager.users[user_id] = {
                "first_seen": datetime.now().isoformat(),
                "username": message.from_user.username,
                "first_name": message.from_user.first_name,
                "last_name": message.from_user.last_name,
                "language": message.from_user.language_code,
                "total_messages": 0,
                "last_active": datetime.now().isoformat(),
                "blocked": False,
                "is_admin": is_admin(message.from_user.id)
            }
            data_manager.stats["total_users"] = len(data_manager.users)
        
        data_manager.users[user_id]["total_messages"] += 1
        data_manager.users[user_id]["last_active"] = datetime.now().isoformat()
        data_manager.users[user_id]["username"] = message.from_user.username
        data_manager.users[user_id]["is_admin"] = is_admin(message.from_user.id)
        
        data_manager.stats["total_messages"] += 1
        data_manager.stats["daily_messages"][today] = data_manager.stats["daily_messages"].get(today, 0) + 1
        
        # Track commands
        if message.text and message.text.startswith('/'):
            cmd = message.text.split()[0]
            data_manager.stats["commands_used"][cmd] = data_manager.stats["commands_used"].get(cmd, 0) + 1
        
        data_manager.save_all()
        
    except Exception as e:
        logger.error(f"Error tracking user: {e}")

def is_blocked(user_id):
    """Check if user is blocked"""
    return str(user_id) in data_manager.blocked_users

# ======================
# DECORATORS
# ======================
def admin_only(func):
    def wrapper(message):
        if not is_admin(message.from_user.id):
            # ইউজারকে তার আইডি জানাও
            bot.reply_to(
                message, 
                f"❌ This command is for admin only.\n\nYour ID: `{message.from_user.id}`\n\nIf you are the owner, this ID should be added to admin list.",
                parse_mode="Markdown"
            )
            return
        return func(message)
    return wrapper

# ======================
# HELPER FUNCTIONS
# ======================
def get_uptime():
    """Get bot uptime"""
    start_time = datetime.fromisoformat(data_manager.stats.get("bot_start_time", datetime.now().isoformat()))
    uptime = datetime.now() - start_time
    days = uptime.days
    hours = uptime.seconds // 3600
    minutes = (uptime.seconds % 3600) // 60
    
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    elif hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m"

def count_active_users(days):
    """Count active users in last X days"""
    cutoff = (datetime.now() - timedelta(days=days)).isoformat()
    count = 0
    for user_data in data_manager.users.values():
        if user_data.get("last_active", "") >= cutoff:
            count += 1
    return count

# ======================
# PUBLIC COMMANDS (সবার জন্য)
# ======================
@bot.message_handler(commands=['start'])
def start_command(message):
    """Handle /start command"""
    track_user(message)
    
    # অটো এডমিন সেটআপ
    is_admin_user = setup_admin(message)
    
    if is_blocked(message.from_user.id):
        bot.reply_to(message, "❌ You are blocked from using this bot.")
        return
    
    user_name = message.from_user.first_name or "User"
    user_id = message.from_user.id
    
    if is_admin_user:
        welcome_text = f"""
👑 **Admin Control Panel Active**

Welcome back Admin {user_name}!

**Your Admin ID:** `{user_id}`

**Available Admin Commands:**
/admin - Open admin panel
/stats - View bot statistics
/users - List all users
/broadcast - Send message to all users
/block <id> - Block a user
/unblock <id> - Unblock a user
/blocked - Show blocked users
/logs - View recent logs
/settings - Bot settings
/addadmin <id> - Add new admin
/removeadmin <id> - Remove admin
/admins - List all admins
/backup - Backup data
/restart - Restart bot
/help - Show all commands
"""
    else:
        welcome_text = f"""
👋 Hello {user_name}!

Welcome to the Admin Bot. 

**Your User ID:** `{user_id}`

Available commands:
/help - Show available commands
/status - Check bot status
/myid - Show your ID
"""
    
    bot.send_message(
        message.chat.id,
        welcome_text,
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['myid'])
def myid_command(message):
    """Show user their ID"""
    bot.reply_to(
        message,
        f"Your Telegram ID: `{message.from_user.id}`",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['status'])
def status_command(message):
    """Handle /status command"""
    track_user(message)
    
    if is_blocked(message.from_user.id):
        return
    
    status_text = f"""
✅ **Bot Status**

• Bot: Online
• Your ID: `{message.from_user.id}`
• Role: {'👑 Admin' if is_admin(message.from_user.id) else '👤 User'}
• Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
    
    bot.send_message(
        message.chat.id,
        status_text,
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['help'])
def help_command(message):
    """Handle /help command"""
    track_user(message)
    
    if is_blocked(message.from_user.id):
        return
    
    if is_admin(message.from_user.id):
        help_text = """
📚 **Admin Commands Help**
══════════════════════

**👑 Admin Management:**
/addadmin <id> - Add new admin
/removeadmin <id> - Remove admin
/admins - List all admins
/myid - Show your ID

**📊 Statistics:**
/stats - View bot statistics
/users - List all users
/user <id> - View user details

**📢 Broadcasting:**
/broadcast - Send message to all users

**🚫 User Management:**
/block <user_id> - Block a user
/unblock <user_id> - Unblock a user
/blocked - List blocked users

**📋 System:**
/logs [lines] - View recent logs
/settings - View/edit settings
/backup - Create data backup
/restart - Restart the bot
/uptime - Show bot uptime
/commands - Show command usage
/ping - Check bot response time
/test - Test bot functionality
"""
    else:
        help_text = f"""
📚 **Available Commands**
═══════════════

/start - Welcome message
/status - Check bot status
/myid - Show your ID
/help - This help

**Your ID:** `{message.from_user.id}`

If you are the bot owner and seeing this, you need to be added as admin.
Contact the bot owner to add your ID to admin list.
"""
    
    bot.send_message(
        message.chat.id,
        help_text,
        parse_mode="Markdown"
    )

# ======================
# ADMIN MANAGEMENT COMMANDS
# ======================
@bot.message_handler(commands=['addadmin'])
@admin_only
def add_admin(message):
    """Add a new admin"""
    try:
        parts = message.text.split()
        if len(parts) != 2:
            raise ValueError
        
        new_admin_id = int(parts[1])
        
        if new_admin_id in data_manager.admins:
            bot.reply_to(message, f"❌ User `{new_admin_id}` is already an admin.")
            return
        
        data_manager.admins.append(new_admin_id)
        data_manager.save_all()
        
        # নিউ এডমিনকে জানাও
        try:
            bot.send_message(
                new_admin_id,
                f"👑 **Congratulations!**\n\nYou have been added as an **ADMIN**.\n\nUse /admin to access admin panel.",
                parse_mode="Markdown"
            )
        except:
            pass
        
        bot.reply_to(message, f"✅ User `{new_admin_id}` added as admin.")
        
    except:
        bot.reply_to(message, "❌ Usage: /addadmin <user_id>")

@bot.message_handler(commands=['removeadmin'])
@admin_only
def remove_admin(message):
    """Remove an admin"""
    try:
        parts = message.text.split()
        if len(parts) != 2:
            raise ValueError
        
        admin_id = int(parts[1])
        
        if admin_id == message.from_user.id:
            bot.reply_to(message, "❌ You cannot remove yourself.")
            return
        
        if admin_id not in data_manager.admins:
            bot.reply_to(message, f"❌ User `{admin_id}` is not an admin.")
            return
        
        data_manager.admins.remove(admin_id)
        data_manager.save_all()
        
        bot.reply_to(message, f"✅ User `{admin_id}` removed from admin list.")
        
    except:
        bot.reply_to(message, "❌ Usage: /removeadmin <user_id>")

@bot.message_handler(commands=['admins'])
@admin_only
def list_admins(message):
    """List all admins"""
    if not data_manager.admins:
        bot.reply_to(message, "❌ No admins found.")
        return
    
    text = "👑 **Admin List**\n═══════════\n\n"
    for i, admin_id in enumerate(data_manager.admins, 1):
        user_info = data_manager.users.get(str(admin_id), {})
        name = user_info.get('first_name', 'Unknown')
        text += f"{i}. `{admin_id}` - {name}\n"
    
    bot.reply_to(message, text, parse_mode="Markdown")

# ======================
# ADMIN PANEL
# ======================
@bot.message_handler(commands=['admin', 'panel'])
@admin_only
def admin_panel(message):
    """Main admin panel with inline buttons"""
    keyboard = InlineKeyboardMarkup(row_width=2)
    
    buttons = [
        InlineKeyboardButton("📊 Statistics", callback_data="admin_stats"),
        InlineKeyboardButton("👥 Users", callback_data="admin_users"),
        InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast"),
        InlineKeyboardButton("🚫 Blocked", callback_data="admin_blocked"),
        InlineKeyboardButton("📋 Logs", callback_data="admin_logs"),
        InlineKeyboardButton("⚙️ Settings", callback_data="admin_settings"),
        InlineKeyboardButton("👑 Admins", callback_data="admin_admins"),
        InlineKeyboardButton("📈 Analytics", callback_data="admin_analytics"),
        InlineKeyboardButton("💾 Backup", callback_data="admin_backup"),
        InlineKeyboardButton("🔄 Restart", callback_data="admin_restart"),
        InlineKeyboardButton("❓ Help", callback_data="admin_help"),
    ]
    
    # Create rows
    row1 = buttons[0:2]
    row2 = buttons[2:4]
    row3 = buttons[4:6]
    row4 = buttons[6:8]
    row5 = buttons[8:10]
    row6 = buttons[10:11]
    
    for row in [row1, row2, row3, row4, row5, row6]:
        keyboard.row(*row)
    
    bot.send_message(
        message.chat.id,
        "👑 **Admin Control Panel**\n\nSelect an option:",
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith('admin_'))
def admin_callback(call):
    """Handle admin panel callbacks"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ Unauthorized!")
        return
    
    action = call.data.replace('admin_', '')
    bot.answer_callback_query(call.id)
    
    if action == "stats":
        show_stats(call.message)
    elif action == "users":
        show_users(call.message)
    elif action == "broadcast":
        start_broadcast(call.message)
    elif action == "blocked":
        show_blocked(call.message)
    elif action == "logs":
        show_logs(call.message)
    elif action == "settings":
        show_settings(call.message)
    elif action == "admins":
        list_admins(call.message)
    elif action == "analytics":
        show_analytics(call.message)
    elif action == "backup":
        backup_data(call.message)
    elif action == "restart":
        restart_bot(call.message)
    elif action == "help":
        help_command(call.message)

# ======================
# STATISTICS COMMANDS
# ======================
@bot.message_handler(commands=['stats'])
@admin_only
def show_stats(message):
    """Show detailed statistics"""
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Calculate top commands
    top_commands = sorted(
        data_manager.stats.get("commands_used", {}).items(),
        key=lambda x: x[1],
        reverse=True
    )[:5]
    
    commands_text = ""
    for cmd, count in top_commands:
        commands_text += f"  • {cmd}: {count}\n"
    
    stats_text = f"""
📊 **Bot Statistics**
════════════════════

**📈 Overview:**
• Total Users: `{data_manager.stats['total_users']}`
• Total Messages: `{data_manager.stats['total_messages']}`
• Today's Messages: `{data_manager.stats['daily_messages'].get(today, 0)}`
• Total Admins: `{len(data_manager.admins)}`

**👥 User Activity:**
• Active Today: `{count_active_users(1)}`
• Active Week: `{count_active_users(7)}`
• Blocked Users: `{len(data_manager.blocked_users)}`

**🤖 Bot Health:**
• Uptime: `{get_uptime()}`
• Status: ✅ Online

**📝 Top Commands:**
{commands_text}

⏱️ Last Updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
    
    bot.send_message(
        message.chat.id,
        stats_text,
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['users'])
@admin_only
def show_users(message):
    """Show users list with pagination"""
    page = 1
    if len(message.text.split()) > 1:
        try:
            page = int(message.text.split()[1])
        except:
            pass
    
    users_per_page = 10
    users_list = list(data_manager.users.items())
    total_pages = (len(users_list) + users_per_page - 1) // users_per_page
    
    if not users_list:
        bot.send_message(message.chat.id, "❌ No users found.")
        return
    
    text = f"👥 **Users List (Page {page}/{total_pages})**\n═══════════════════\n\n"
    
    start_idx = (page - 1) * users_per_page
    end_idx = min(start_idx + users_per_page, len(users_list))
    
    for user_id, user_data in users_list[start_idx:end_idx]:
        last_active = datetime.fromisoformat(user_data['last_active']).strftime('%Y-%m-%d %H:%M')
        
        if is_blocked(int(user_id)):
            status = "🔴"
        elif user_data.get('is_admin', False):
            status = "👑"
        else:
            status = "🟢"
        
        name = user_data.get('first_name', 'Unknown')
        msgs = user_data.get('total_messages', 0)
        
        text += f"{status} **{name}**\n"
        text += f"   ID: `{user_id}`\n"
        text += f"   Messages: {msgs}\n"
        text += f"   Last: {last_active}\n\n"
    
    # Add navigation
    if total_pages > 1:
        text += f"\n**Navigation:** /users {page-1 if page > 1 else ''} ◀️  📄 {page}/{total_pages}  ▶️ /users {page+1 if page < total_pages else ''}"
    
    bot.send_message(
        message.chat.id,
        text,
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['user'])
@admin_only
def show_user_details(message):
    """Show detailed user information"""
    try:
        user_id = message.text.split()[1]
    except:
        bot.send_message(message.chat.id, "❌ Usage: /user <user_id>")
        return
    
    user_data = data_manager.users.get(user_id)
    if not user_data:
        bot.send_message(message.chat.id, f"❌ User {user_id} not found.")
        return
    
    first_seen = datetime.fromisoformat(user_data['first_seen']).strftime('%Y-%m-%d %H:%M')
    last_active = datetime.fromisoformat(user_data['last_active']).strftime('%Y-%m-%d %H:%M')
    
    role = "👑 Admin" if user_data.get('is_admin', False) else "👤 User"
    status = "🔴 Blocked" if is_blocked(int(user_id)) else "🟢 Active"
    
    text = f"""
👤 **User Details**
══════════════

**ID:** `{user_id}`
**Name:** {user_data.get('first_name', 'N/A')} {user_data.get('last_name', '')}
**Username:** @{user_data.get('username', 'N/A')}
**Language:** {user_data.get('language', 'N/A')}
**Role:** {role}
**Status:** {status}

**📊 Activity:**
• Total Messages: `{user_data.get('total_messages', 0)}`
• First Seen: {first_seen}
• Last Active: {last_active}

**Commands:**
/block {user_id} - Block user
/unblock {user_id} - Unblock user
/addadmin {user_id} - Make admin
/removeadmin {user_id} - Remove admin
"""
    
    bot.send_message(
        message.chat.id,
        text,
        parse_mode="Markdown"
    )

# ======================
# BROADCAST COMMANDS
# ======================
@bot.message_handler(commands=['broadcast'])
@admin_only
def start_broadcast(message):
    """Start broadcast to all users"""
    msg = bot.send_message(
        message.chat.id,
        "📢 **Broadcast Message**\n\nSend the message you want to broadcast to all users:\n\n/cancel - Cancel",
        parse_mode="Markdown"
    )
    bot.register_next_step_handler(msg, process_broadcast)

def process_broadcast(message):
    """Process broadcast message"""
    if message.text == '/cancel':
        bot.send_message(message.chat.id, "✅ Broadcast cancelled.")
        return
    
    # Store for confirmation
    data_manager.broadcast_queue.append({
        "text": message.text,
        "time": datetime.now().isoformat()
    })
    data_manager.save_all()
    
    # Send preview
    preview = f"📢 **Broadcast Preview**\n\n{message.text}\n\nSend to {len(data_manager.users)} users?"
    
    keyboard = InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        InlineKeyboardButton("✅ Yes, Send", callback_data="confirm_broadcast"),
        InlineKeyboardButton("❌ No, Cancel", callback_data="cancel_broadcast")
    )
    
    bot.send_message(
        message.chat.id,
        preview,
        reply_markup=keyboard,
        parse_mode="Markdown"
    )

@bot.callback_query_handler(func=lambda call: call.data in ["confirm_broadcast", "cancel_broadcast"])
def broadcast_confirmation(call):
    """Handle broadcast confirmation"""
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ Unauthorized!")
        return
    
    if call.data == "cancel_broadcast":
        bot.edit_message_text(
            "❌ Broadcast cancelled.",
            call.message.chat.id,
            call.message.message_id
        )
        return
    
    # Start broadcasting
    bot.edit_message_text(
        "📤 **Broadcasting...**\n\nSending messages to all users...",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="Markdown"
    )
    
    if not data_manager.broadcast_queue:
        bot.send_message(call.message.chat.id, "❌ No broadcast in queue.")
        return
    
    broadcast = data_manager.broadcast_queue[-1]
    broadcast_text = broadcast["text"]
    
    success = 0
    failed = 0
    
    for user_id in data_manager.users:
        try:
            if not is_blocked(int(user_id)):
                bot.send_message(
                    int(user_id),
                    f"📢 **Broadcast Message**\n\n{broadcast_text}",
                    parse_mode="Markdown"
                )
                success += 1
            time.sleep(0.05)
        except Exception as e:
            failed += 1
            logger.error(f"Broadcast failed to {user_id}: {e}")
    
    bot.send_message(
        call.message.chat.id,
        f"✅ **Broadcast Complete**\n\n✓ Success: {success}\n✗ Failed: {failed}",
        parse_mode="Markdown"
    )

# ======================
# USER MANAGEMENT
# ======================
@bot.message_handler(commands=['block', 'unblock'])
@admin_only
def block_unblock(message):
    """Block or unblock a user"""
    try:
        parts = message.text.split()
        if len(parts) != 2:
            raise ValueError
        
        cmd, user_id = parts
        user_id = str(int(user_id))
        
        if cmd == '/block':
            data_manager.blocked_users.add(user_id)
            if user_id in data_manager.users:
                data_manager.users[user_id]['blocked'] = True
            msg = f"✅ User `{user_id}` blocked."
        else:
            data_manager.blocked_users.discard(user_id)
            if user_id in data_manager.users:
                data_manager.users[user_id]['blocked'] = False
            msg = f"✅ User `{user_id}` unblocked."
        
        data_manager.save_all()
        
    except:
        msg = "❌ Usage: /block <user_id> or /unblock <user_id>"
    
    bot.send_message(message.chat.id, msg, parse_mode="Markdown")

@bot.message_handler(commands=['blocked'])
@admin_only
def show_blocked(message):
    """Show blocked users list"""
    if not data_manager.blocked_users:
        bot.send_message(message.chat.id, "✅ No blocked users.")
        return
    
    text = "🚫 **Blocked Users**\n═══════════\n\n"
    for user_id in data_manager.blocked_users:
        user_info = data_manager.users.get(str(user_id), {})
        name = user_info.get('first_name', 'Unknown')
        text += f"• `{user_id}` - {name}\n"
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

# ======================
# SYSTEM COMMANDS
# ======================
@bot.message_handler(commands=['logs'])
@admin_only
def show_logs(message):
    """Show recent logs"""
    try:
        lines = int(message.text.split()[1]) if len(message.text.split()) > 1 else 30
    except:
        lines = 30
    
    try:
        if not os.path.exists(LOG_FILE):
            bot.send_message(message.chat.id, "❌ No log file found.")
            return
        
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            log_lines = f.readlines()[-lines:]
        
        log_text = "📋 **Recent Logs**\n═══════════\n\n```\n"
        log_text += "".join(log_lines)
        log_text += "\n```"
        
        if len(log_text) > 4000:
            log_text = log_text[:4000] + "\n...```"
        
        bot.send_message(
            message.chat.id,
            log_text,
            parse_mode="Markdown"
        )
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Error reading logs: {e}")

@bot.message_handler(commands=['settings'])
@admin_only
def show_settings(message):
    """Show bot settings"""
    settings = data_manager.settings
    
    text = f"""
⚙️ **Bot Settings**
══════════════

**General Settings:**
• Welcome Message: `{settings.get('welcome_message', True)}`
• Maintenance Mode: `{settings.get('maintenance_mode', False)}`
• Total Users: `{len(data_manager.users)}`
• Total Admins: `{len(data_manager.admins)}`
• Blocked Users: `{len(data_manager.blocked_users)}`

**Your ID:** `{message.from_user.id}`

**Commands:**
/set welcome [on/off] - Toggle welcome message
/set maintenance [on/off] - Toggle maintenance mode
/save - Save all data
/reload - Reload data from files
"""
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['set'])
@admin_only
def set_setting(message):
    """Change a setting"""
    try:
        parts = message.text.split()
        if len(parts) < 3:
            raise ValueError
        
        setting = parts[1].lower()
        value = parts[2].lower()
        
        if setting == "welcome":
            data_manager.settings["welcome_message"] = (value == "on")
            msg = f"✅ Welcome message set to: {value == 'on'}"
            
        elif setting == "maintenance":
            data_manager.settings["maintenance_mode"] = (value == "on")
            msg = f"✅ Maintenance mode set to: {value == 'on'}"
            
        else:
            msg = "❌ Unknown setting"
        
        data_manager.save_all()
        
    except:
        msg = "❌ Usage: /set [setting] [on/off]"
    
    bot.send_message(message.chat.id, msg)

@bot.message_handler(commands=['analytics'])
@admin_only
def show_analytics(message):
    """Show detailed analytics"""
    # Calculate hourly usage
    hourly_usage = defaultdict(int)
    for user_data in data_manager.users.values():
        try:
            last_active = datetime.fromisoformat(user_data['last_active'])
            hour = last_active.hour
            hourly_usage[hour] += 1
        except:
            pass
    
    peak_hours = sorted(hourly_usage.items(), key=lambda x: x[1], reverse=True)[:3]
    total_days = len(data_manager.stats.get("daily_messages", {}))
    avg_daily = data_manager.stats['total_messages'] / max(total_days, 1)
    
    text = f"""
📈 **Analytics Dashboard**
══════════════════

**📊 Usage Patterns:**
• Peak Hours: {', '.join([f"{h}:00 ({c})" for h, c in peak_hours])}
• Avg Daily Messages: `{avg_daily:.1f}`

**👥 User Statistics:**
• Avg Messages/User: `{data_manager.stats['total_messages'] / max(data_manager.stats['total_users'], 1):.1f}`
• New Users Today: `{count_active_users(1)}`
• Admin/User Ratio: `1:{max(data_manager.stats['total_users'] / max(len(data_manager.admins), 1), 1):.1f}`

**📝 Command Usage:**
• Most Used: `{max(data_manager.stats.get('commands_used', {}), key=lambda k: data_manager.stats.get('commands_used', {}).get(k, 0), default='None')}`
• Total Commands: `{sum(data_manager.stats.get('commands_used', {}).values())}`
"""
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['backup'])
@admin_only
def backup_data(message):
    """Create data backup"""
    try:
        backup_name = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        backup = {
            "users": data_manager.users,
            "stats": data_manager.stats,
            "settings": data_manager.settings,
            "admins": data_manager.admins,
            "blocked": list(data_manager.blocked_users),
            "timestamp": datetime.now().isoformat()
        }
        
        with open(backup_name, 'w', encoding='utf-8') as f:
            json.dump(backup, f, indent=2, ensure_ascii=False)
        
        with open(backup_name, 'rb') as f:
            bot.send_document(
                message.chat.id,
                f,
                caption=f"✅ Backup created: {backup_name}"
            )
        
        os.remove(backup_name)
        
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Backup failed: {e}")

@bot.message_handler(commands=['save'])
@admin_only
def save_data_command(message):
    """Manually save all data"""
    data_manager.save_all()
    bot.send_message(message.chat.id, "✅ All data saved.")

@bot.message_handler(commands=['reload'])
@admin_only
def reload_data(message):
    """Reload data from files"""
    data_manager.__init__()
    bot.send_message(message.chat.id, "✅ Data reloaded.")

@bot.message_handler(commands=['ping'])
@admin_only
def ping_command(message):
    """Check bot response time"""
    start_time = time.time()
    msg = bot.send_message(message.chat.id, "🏓 Pinging...")
    end_time = time.time()
    
    response_time = round((end_time - start_time) * 1000, 2)
    
    bot.edit_message_text(
        f"🏓 **Pong!**\n\nResponse Time: `{response_time}ms`",
        message.chat.id,
        msg.message_id,
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['uptime'])
@admin_only
def uptime_command(message):
    """Show bot uptime"""
    uptime = get_uptime()
    start_time = datetime.fromisoformat(data_manager.stats.get("bot_start_time", datetime.now().isoformat()))
    
    text = f"""
⏱️ **Bot Uptime**

• Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}
• Uptime: `{uptime}`
• Status: ✅ Online
"""
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['commands'])
@admin_only
def commands_usage(message):
    """Show command usage statistics"""
    commands = data_manager.stats.get("commands_used", {})
    
    if not commands:
        bot.send_message(message.chat.id, "📝 No commands used yet.")
        return
    
    sorted_commands = sorted(commands.items(), key=lambda x: x[1], reverse=True)
    
    text = "📝 **Command Usage Statistics**\n═══════════════════\n\n"
    
    for cmd, count in sorted_commands[:10]:
        percentage = (count / sum(commands.values())) * 100
        bar = "█" * int(percentage / 5) + "░" * (20 - int(percentage / 5))
        text += f"{cmd}: {count} times\n{bar} {percentage:.1f}%\n\n"
    
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

@bot.message_handler(commands=['test'])
@admin_only
def test_command(message):
    """Test bot functionality"""
    bot.send_message(
        message.chat.id,
        "✅ **Bot is working normally**\n\nAll systems operational.",
        parse_mode="Markdown"
    )

@bot.message_handler(commands=['restart'])
@admin_only
def restart_bot(message):
    """Restart the bot"""
    bot.send_message(
        message.chat.id,
        "🔄 **Restarting bot...**\nBot will be back in a few seconds."
    )
    
    data_manager.save_all()
    time.sleep(2)
    os.execl(sys.executable, sys.executable, *sys.argv)

@bot.message_handler(commands=['cancel'])
def cancel_command(message):
    """Cancel current operation"""
    bot.send_message(message.chat.id, "✅ Operation cancelled.")

# ======================
# MESSAGE HANDLER FOR REGULAR USERS
# ======================
@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    """Handle all other messages"""
    track_user(message)
    
    if is_blocked(message.from_user.id):
        return
    
    # শুধু কমান্ড না হলে রেসপন্স দাও
    if message.text and not message.text.startswith('/'):
        if is_admin(message.from_user.id):
            bot.reply_to(
                message,
                "Use /admin to access admin panel or /help for commands."
            )
        else:
            bot.reply_to(
                message,
                f"This bot is for administrative purposes.\n\nYour ID: `{message.from_user.id}`\n\nUse /help for available commands."
            )

# ======================
# MAIN FUNCTION
# ======================
def main():
    """Main function to start the bot"""
    try:
        print("\n" + "="*70)
        print("👑 ADMIN BOT - AUTO ADMIN DETECTION")
        print("="*70)
        print(f"• Bot Token: {BOT_TOKEN[:10]}...")
        print(f"• Total Users: {len(data_manager.users)}")
        print(f"• Existing Admins: {len(data_manager.admins)}")
        if data_manager.admins:
            print(f"• Admin IDs: {data_manager.admins}")
        print(f"• Blocked Users: {len(data_manager.blocked_users)}")
        print(f"• Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*70)
        print("📝 **IMPORTANT:** First user to send /start will become ADMIN")
        print("="*70)
        print("✅ Bot is running! Press Ctrl+C to stop.\n")
        
        # Remove webhook
        logger.info("Removing webhook...")
        bot.remove_webhook()
        time.sleep(1)
        
        # Start polling
        logger.info("Starting bot...")
        bot.infinity_polling(timeout=60, long_polling_timeout=60)
        
    except KeyboardInterrupt:
        print("\n\n👋 Bot stopped by user.")
        logger.info("Bot stopped by user")
        
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        print(f"\n❌ Fatal error: {e}")
        
    finally:
        data_manager.save_all()
        print("✅ Data saved.")
        logger.info("Bot shutdown complete.")

# ======================
# ENTRY POINT
# ======================
if __name__ == "__main__":
    main()