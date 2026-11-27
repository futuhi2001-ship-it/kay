import asyncio
import json
import logging
import os
from pathlib import Path

from deep_translator import GoogleTranslator
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import Forbidden, TelegramError
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# --------------------------------------------------
# LOGGING
# --------------------------------------------------

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

REDIRECT_URL = "https://t.me/highplugaus"

DATA_DIR = Path(os.environ.get("DATA_DIR", "."))
DATA_FILE = DATA_DIR / "users.json"
MODE_FILE = DATA_DIR / "bot_mode.json"

MAX_CHARS = 4500

# Translator mode is the default.
GLOBAL_BOT_MODE = "REVERSE"

LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "de": "German",
    "pt": "Portuguese",
    "it": "Italian",
    "ru": "Russian",
    "ar": "Arabic",
    "hi": "Hindi",
    "tr": "Turkish",
    "zh-CN": "Chinese",
    "ja": "Japanese",
    "ko": "Korean",
    "id": "Indonesian",
    "sw": "Swahili",
}

USERS = {}


# --------------------------------------------------
# MODE STORAGE
# --------------------------------------------------

def load_mode():
    global GLOBAL_BOT_MODE

    try:
        if MODE_FILE.exists():
            data = json.loads(MODE_FILE.read_text(encoding="utf-8"))
            mode = data.get("mode", "REVERSE")

            if mode in ("REDIRECT", "REVERSE"):
                GLOBAL_BOT_MODE = mode

    except Exception as exc:
        logger.warning("Could not load bot mode: %s", exc)


def save_mode():
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        MODE_FILE.write_text(
            json.dumps({"mode": GLOBAL_BOT_MODE}),
            encoding="utf-8"
        )

    except Exception as exc:
        logger.warning("Could not save bot mode: %s", exc)


def set_mode(mode):
    global GLOBAL_BOT_MODE

    if mode not in ("REDIRECT", "REVERSE"):
        return

    GLOBAL_BOT_MODE = mode
    save_mode()

    logger.info("Bot mode changed to %s", mode)


# --------------------------------------------------
# USER STORAGE
# --------------------------------------------------

def load_users():
    global USERS

    try:
        if DATA_FILE.exists():
            USERS = json.loads(
                DATA_FILE.read_text(encoding="utf-8")
            )

    except Exception as exc:
        logger.warning("Could not load users: %s", exc)
        USERS = {}


def save_users():
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        DATA_FILE.write_text(
            json.dumps(USERS),
            encoding="utf-8"
        )

    except Exception as exc:
        logger.warning("Could not save users: %s", exc)


def get_user(user_id):
    key = str(user_id)

    if key not in USERS:
        USERS[key] = {
            "lang": "en",
            "announcements": True
        }
        save_users()

    return USERS[key]


# --------------------------------------------------
# KEYBOARDS
# --------------------------------------------------

def redirect_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🚀 Join @highplugaus",
                url=REDIRECT_URL
            )
        ]
    ])


def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌐 Choose language",
                callback_data="menu:lang"
            )
        ],
        [
            InlineKeyboardButton(
                "🚀 Join @highplugaus",
                url=REDIRECT_URL
            )
        ]
    ])


def language_keyboard():
    rows = []
    row = []

    for code, name in LANGUAGES.items():
        row.append(
            InlineKeyboardButton(
                name,
                callback_data="lang:" + code
            )
        )

        if len(row) == 3:
            rows.append(row)
            row = []

    if row:
        rows.append(row)

    return InlineKeyboardMarkup(rows)


# --------------------------------------------------
# REDIRECT MODE MESSAGE
# --------------------------------------------------

def redirect_message():
    return (
        "👋 Welcome!\n\n"
        "💰 Want to learn how to earn passive income?\n\n"
        "Discover more about automated trading and get "
        "access to a free EA (Expert Advisor).\n\n"
        "📈 Join our trading community to learn more.\n\n"
        "👇 Tap the button below to get started!"
    )


# --------------------------------------------------
# ADMIN MODE SWITCH
# --------------------------------------------------

async def mode_switch(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not update.effective_user:
        return

    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        return

    keyword = (update.message.text or "").strip().upper()

    if keyword == "REDIRECT":

        set_mode("REDIRECT")

        await update.message.reply_text(
            "✅ REDIRECT MODE ACTIVATED.\n\n"
            "The bot will now display the promotional message "
            "and the @highplugaus button."
        )

    elif keyword == "REVERSE":

        set_mode("REVERSE")

        await update.message.reply_text(
            "✅ TRANSLATOR MODE ACTIVATED.\n\n"
            "The bot has returned to normal translation mode."
        )


# --------------------------------------------------
# START COMMAND
# --------------------------------------------------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":

        await update.message.reply_text(
            redirect_message(),
            reply_markup=redirect_keyboard()
        )

        return

    user = get_user(update.effective_user.id)

    target = LANGUAGES.get(user["lang"], "English")

    text = (
        "👋 Welcome to the Translator Bot!\n\n"
        "Send me any text and I will translate it for you.\n\n"
        "🌐 Current target language: "
        + target
        + "\n\nUse /lang to change your language."
    )

    await update.message.reply_text(
        text,
        reply_markup=main_keyboard()
    )


# --------------------------------------------------
# HELP COMMAND
# --------------------------------------------------

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            redirect_message(),
            reply_markup=redirect_keyboard()
        )
        return

    text = (
        "📖 HOW TO USE THIS BOT\n\n"
        "Send any text to translate it.\n\n"
        "Available commands:\n"
        "/start - Start the bot\n"
        "/help - Help information\n"
        "/lang - Choose language\n"
        "/learn - Visit @highplugaus\n"
        "/stop - Stop announcements\n"
        "/resume - Receive announcements again"
    )

    await update.message.reply_text(
        text,
        reply_markup=main_keyboard()
    )


# --------------------------------------------------
# LANGUAGE COMMAND
# --------------------------------------------------

async def lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    await update.message.reply_text(
        "🌐 Choose the language to translate into:",
        reply_markup=language_keyboard()
    )


# --------------------------------------------------
# LEARN COMMAND
# --------------------------------------------------

async def learn_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "🚀 Visit @highplugaus:",
        reply_markup=redirect_keyboard()
    )


# --------------------------------------------------
# STOP ANNOUNCEMENTS
# --------------------------------------------------

async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    get_user(update.effective_user.id)["announcements"] = False
    save_users()

    await update.message.reply_text(
        "✅ Announcements stopped. Use /resume to turn them back on."
    )


# --------------------------------------------------
# RESUME ANNOUNCEMENTS
# --------------------------------------------------

async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    get_user(update.effective_user.id)["announcements"] = True
    save_users()

    await update.message.reply_text(
        "✅ Announcements are back on."
    )


# --------------------------------------------------
# CALLBACK HANDLER
# --------------------------------------------------

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    await query.answer()

    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    data = query.data or ""

    if data == "menu:lang":

        await query.message.reply_text(
            "🌐 Choose the language to translate into:",
            reply_markup=language_keyboard()
        )

    elif data.startswith("lang:"):

        code = data.split(":", 1)[1]

        if code in LANGUAGES:

            get_user(query.from_user.id)["lang"] = code
            save_users()

            await query.message.reply_text(
                "✅ Target language set to "
                + LANGUAGES[code]
                + ". Send me some text!"
            )


# --------------------------------------------------
# TRANSLATION HANDLER
# --------------------------------------------------

async def translate_text(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    text = (update.message.text or "").strip()

    if not text:
        return

    if len(text) > MAX_CHARS:

        await update.message.reply_text(
            "⚠️ Text is too long. Maximum "
            + str(MAX_CHARS)
            + " characters."
        )
        return

    user = get_user(update.effective_user.id)
    target = user["lang"]

    try:

        translated = await asyncio.to_thread(
            GoogleTranslator(
                source="auto",
                target=target
            ).translate,
            text
        )

    except Exception as exc:

        logger.warning("Translation failed: %s", exc)

        await update.message.reply_text(
            "❌ Translation failed. Please try again."
        )
        return

    await update.message.reply_text(
        translated or "(no translation returned)"
    )


# --------------------------------------------------
# ADMIN BROADCAST
# --------------------------------------------------

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        return

    message = " ".join(context.args).strip()

    if not message:

        await update.message.reply_text(
            "Usage: /broadcast your message here"
        )
        return

    keyboard = redirect_keyboard()

    sent = 0
    failed = 0

    for user_id, info in list(USERS.items()):

        if not info.get("announcements", True):
            continue

        try:

            await context.bot.send_message(
                chat_id=int(user_id),
                text="📢 ANNOUNCEMENT\n\n" + message,
                reply_markup=keyboard
            )

            sent += 1

        except Forbidden:

            USERS[user_id]["announcements"] = False
            failed += 1

        except TelegramError as exc:

            logger.warning(
                "Broadcast failed for %s: %s",
                user_id,
                exc
            )
            failed += 1

        await asyncio.sleep(0.05)

    save_users()

    await update.message.reply_text(
        "✅ Broadcast finished!\n"
        "Sent: " + str(sent) + "\n"
        "Failed: " + str(failed)
    )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    load_users()
    load_mode()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    # Admin-only mode keywords.
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            mode_switch
        ),
        group=-1
    )

    app.add_handler(
        CommandHandler("start", start_command)
    )

    app.add_handler(
        CommandHandler("help", help_command)
    )

    app.add_handler(
        CommandHandler("lang", lang_command)
    )

    app.add_handler(
        CommandHandler("learn", learn_command)
    )

    app.add_handler(
        CommandHandler("stop", stop_command)
    )

    app.add_handler(
        CommandHandler("resume", resume_command)
    )

    app.add_handler(
        CommandHandler("broadcast", broadcast_command)
    )

    app.add_handler(
        CallbackQueryHandler(callback_handler)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            translate_text
        )
    )

    logger.info("Bot started in %s mode", GLOBAL_BOT_MODE)

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
