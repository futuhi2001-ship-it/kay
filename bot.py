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

# Telegram redirect destination
LEARN_URL = "https://t.me/highplugaus"

DATA_DIR = Path(os.environ.get("DATA_DIR", "."))
DATA_FILE = DATA_DIR / "users.json"

MAX_CHARS = 4500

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

# --------------------------------------------------
# USER STORAGE
# --------------------------------------------------

USERS = {}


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

def learn_button():
    return InlineKeyboardButton(
        "🚀 Join @highplugaus",
        url=LEARN_URL
    )


def main_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌐 Choose language",
                callback_data="menu:lang"
            )
        ],
        [learn_button()]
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
# START COMMAND
# --------------------------------------------------

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    user = get_user(update.effective_user.id)

    target = LANGUAGES.get(
        user["lang"],
        "English"
    )

    text = (
        "👋 Welcome to the Translator Bot!\n\n"
        "Send me any text and I will translate it for you.\n\n"
        "🌐 Current target language: " + target + "\n\n"
        "Use /lang to change your language.\n\n"
        "🚀 Join @highplugaus for more updates."
    )

    await update.message.reply_text(
        text,
        reply_markup=main_keyboard()
    )


# --------------------------------------------------
# HELP COMMAND
# --------------------------------------------------

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = (
        "📖 HOW TO USE THIS BOT\n\n"
        "1. Send any text to translate it.\n"
        "2. Use /lang to choose your target language.\n"
        "3. Use /learn to visit @highplugaus.\n\n"
        "Available commands:\n"
        "/start - Start the bot\n"
        "/help - Help information\n"
        "/lang - Choose language\n"
        "/learn - Visit @highplugaus\n"
        "/stop - Stop announcements\n"
        "/resume - Receive announcements again\n\n"
        "🚀 Join @highplugaus for more updates."
    )

    await update.message.reply_text(
        text,
        reply_markup=main_keyboard()
    )


# --------------------------------------------------
# LANGUAGE COMMAND
# --------------------------------------------------

async def lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "🌐 Choose the language to translate into:",
        reply_markup=language_keyboard()
    )


# --------------------------------------------------
# LEARN / REDIRECT COMMAND
# --------------------------------------------------

async def learn_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    keyboard = InlineKeyboardMarkup([
        [learn_button()]
    ])

    await update.message.reply_text(
        "🚀 Visit @highplugaus by tapping the button below:",
        reply_markup=keyboard
    )


# --------------------------------------------------
# STOP ANNOUNCEMENTS
# --------------------------------------------------

async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    get_user(update.effective_user.id)["announcements"] = False

    save_users()

    await update.message.reply_text(
        "✅ You will no longer receive announcements.\n"
        "Use /resume to turn them back on."
    )


# --------------------------------------------------
# RESUME ANNOUNCEMENTS
# --------------------------------------------------

async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    get_user(update.effective_user.id)["announcements"] = True

    save_users()

    await update.message.reply_text(
        "✅ Announcements are back on."
    )


# --------------------------------------------------
# BUTTON CALLBACK HANDLER
# --------------------------------------------------

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    await query.answer()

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

    text = (update.message.text or "").strip()

    if not text:
        return

    if len(text) > MAX_CHARS:

        await update.message.reply_text(
            "⚠️ That text is too long. Please keep it under "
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
            "❌ Sorry, translation failed. Please try again."
        )

        return

    await update.message.reply_text(
        translated or "(no translation returned)"
    )


# --------------------------------------------------
# ADMIN BROADCAST COMMAND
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

    keyboard = InlineKeyboardMarkup([
        [learn_button()]
    ])

    footer = (
        "\n\n🚀 Follow @highplugaus for more updates."
        "\n\n(Send /stop to stop receiving announcements.)"
    )

    sent = 0
    failed = 0

    for user_id, info in list(USERS.items()):

        if not info.get("announcements", True):
            continue

        try:

            await context.bot.send_message(
                chat_id=int(user_id),
                text="📢 ANNOUNCEMENT\n\n" + message + footer,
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
        "✅ Broadcast finished!\n\n"
        "Sent: " + str(sent) + "\n"
        "Failed: " + str(failed)
    )


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

def main():

    load_users()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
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

    logger.info("Translator Bot is running...")
    logger.info("Redirect destination: %s", LEARN_URL)

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
