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
    ApplicationHandlerStop,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ==================================================
# CONFIGURATION
# ==================================================

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))

REDIRECT_URL = "https://t.me/highplugaus"

DATA_DIR = Path(os.environ.get("DATA_DIR", "."))
USERS_FILE = DATA_DIR / "users.json"
MODE_FILE = DATA_DIR / "bot_mode.json"

MAX_CHARS = 4500

# REVERSE = Translator
# REDIRECT = Username promotion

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


# ==================================================
# MODE STORAGE
# ==================================================

def load_mode():
    global GLOBAL_BOT_MODE

    try:
        if MODE_FILE.exists():
            data = json.loads(
                MODE_FILE.read_text(encoding="utf-8")
            )

            mode = data.get("mode", "REVERSE")

            if mode in ("REDIRECT", "REVERSE"):
                GLOBAL_BOT_MODE = mode

    except Exception as exc:
        logger.error("Mode loading error: %s", exc)


def save_mode():
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        MODE_FILE.write_text(
            json.dumps({"mode": GLOBAL_BOT_MODE}),
            encoding="utf-8"
        )

    except Exception as exc:
        logger.error("Mode saving error: %s", exc)


def set_mode(mode):
    global GLOBAL_BOT_MODE

    if mode not in ("REDIRECT", "REVERSE"):
        return

    GLOBAL_BOT_MODE = mode
    save_mode()

    logger.info("BOT MODE CHANGED TO: %s", mode)


# ==================================================
# USER STORAGE
# ==================================================

def load_users():
    global USERS

    try:
        if USERS_FILE.exists():
            USERS = json.loads(
                USERS_FILE.read_text(encoding="utf-8")
            )

    except Exception as exc:
        logger.error("User loading error: %s", exc)
        USERS = {}


def save_users():
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        USERS_FILE.write_text(
            json.dumps(USERS),
            encoding="utf-8"
        )

    except Exception as exc:
        logger.error("User saving error: %s", exc)


def get_user(user_id):
    key = str(user_id)

    if key not in USERS:
        USERS[key] = {
            "lang": "en",
            "announcements": True
        }
        save_users()

    return USERS[key]


# ==================================================
# KEYBOARDS
# ==================================================

def translator_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "🌐 Choose language",
                callback_data="menu:lang"
            )
        ]
    ])


def redirect_keyboard():
    return InlineKeyboardMarkup([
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


# ==================================================
# REDIRECT MESSAGE
# ==================================================

def redirect_message():
    return (
        "👋 Welcome!\n\n"
        "📈 Interested in learning about automated trading?\n\n"
        "Discover more about Expert Advisors (EA) "
        "and our trading community.\n\n"
        "👇 Tap below to visit our channel!"
    )


# ==================================================
# SECRET MODE SWITCH
# ==================================================

async def mode_switch(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if not update.message or not update.effective_user:
        return

    keyword = (update.message.text or "").strip().upper()

    if keyword not in ("REDIRECT", "REVERSE"):
        return

    # Only the configured admin can change the mode.
    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        raise ApplicationHandlerStop

    if keyword == "REDIRECT":

        set_mode("REDIRECT")

        await update.message.reply_text(
            "✅ REDIRECT MODE ACTIVATED.\n\n"
            "The bot will now display the @highplugaus promotion."
        )

    elif keyword == "REVERSE":

        set_mode("REVERSE")

        await update.message.reply_text(
            "✅ REVERSE MODE ACTIVATED.\n\n"
            "The bot is now a pure translator.\n"
            "No promotional username or buttons will be displayed."
        )

    # Prevent the keyword from being translated.
    raise ApplicationHandlerStop


# ==================================================
# START COMMAND
# ==================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":

        await update.message.reply_text(
            redirect_message(),
            reply_markup=redirect_keyboard()
        )

        return

    # PURE TRANSLATOR MODE
    user = get_user(update.effective_user.id)

    target = LANGUAGES.get(user["lang"], "English")

    await update.message.reply_text(
        "👋 Welcome to the Translator Bot!\n\n"
        "Send me any text and I will translate it for you.\n\n"
        "🌐 Current target language: "
        + target
        + "\n\nUse /lang to change your target language.",
        reply_markup=translator_keyboard()
    )


# ==================================================
# HELP COMMAND
# ==================================================

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            redirect_message(),
            reply_markup=redirect_keyboard()
        )
        return

    await update.message.reply_text(
        "📖 TRANSLATOR BOT HELP\n\n"
        "Send any text to translate it.\n\n"
        "Commands:\n"
        "/start - Start the translator\n"
        "/help - Help information\n"
        "/lang - Choose your language\n"
        "/stop - Stop announcements\n"
        "/resume - Resume announcements"
    )


# ==================================================
# LANGUAGE COMMAND
# ==================================================

async def lang_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE != "REVERSE":
        return

    await update.message.reply_text(
        "🌐 Choose the language to translate into:",
        reply_markup=language_keyboard()
    )


# ==================================================
# STOP ANNOUNCEMENTS
# ==================================================

async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE != "REVERSE":
        return

    get_user(update.effective_user.id)["announcements"] = False
    save_users()

    await update.message.reply_text(
        "✅ Announcements stopped. Use /resume to turn them back on."
    )


# ==================================================
# RESUME ANNOUNCEMENTS
# ==================================================

async def resume_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE != "REVERSE":
        return

    get_user(update.effective_user.id)["announcements"] = True
    save_users()

    await update.message.reply_text(
        "✅ Announcements are enabled again."
    )


# ==================================================
# CALLBACK HANDLER
# ==================================================

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):

    query = update.callback_query

    await query.answer()

    # No translator buttons should work in redirect mode.
    if GLOBAL_BOT_MODE != "REVERSE":
        return

    data = query.data or ""

    if data == "menu:lang":

        await query.message.reply_text(
            "🌐 Choose your target language:",
            reply_markup=language_keyboard()
        )

    elif data.startswith("lang:"):

        code = data.split(":", 1)[1]

        if code in LANGUAGES:

            get_user(query.from_user.id)["lang"] = code
            save_users()

            await query.message.reply_text(
                "✅ Target language changed to "
                + LANGUAGES[code]
                + ". Send me some text!"
            )


# ==================================================
# TRANSLATION HANDLER
# ==================================================

async def translate_text(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if GLOBAL_BOT_MODE != "REVERSE":
        return

    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()

    if not text:
        return

    if len(text) > MAX_CHARS:

        await update.message.reply_text(
            "⚠️ Your text is too long. Maximum "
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

        logger.exception("Translation failed: %s", exc)

        await update.message.reply_text(
            "❌ Translation failed. Please try again."
        )
        return

    await update.message.reply_text(
        translated or "(No translation returned)"
    )


# ==================================================
# ADMIN BROADCAST
# ==================================================

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        return

    if GLOBAL_BOT_MODE != "REVERSE":
        await update.message.reply_text(
            "Broadcast is unavailable in REDIRECT mode."
        )
        return

    message = " ".join(context.args).strip()

    if not message:
        await update.message.reply_text(
            "Usage: /broadcast your message here"
        )
        return

    sent = 0
    failed = 0

    for user_id, info in list(USERS.items()):

        if not info.get("announcements", True):
            continue

        try:

            await context.bot.send_message(
                chat_id=int(user_id),
                text="📢 ANNOUNCEMENT\n\n" + message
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
        "Broadcast finished.\n"
        "Sent: " + str(sent) + "\n"
        "Failed: " + str(failed)
    )


# ==================================================
# ADMIN MODE STATUS
# ==================================================

async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):

    if ADMIN_ID == 0 or update.effective_user.id != ADMIN_ID:
        return

    await update.message.reply_text(
        "Current bot mode: " + GLOBAL_BOT_MODE
    )


# ==================================================
# MAIN
# ==================================================

def main():

    load_users()
    load_mode()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    # IMPORTANT:
    # Group -1 checks mode keywords before normal text handlers.
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            mode_switch
        ),
        group=-1
    )

    # Commands
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("lang", lang_command))
    app.add_handler(CommandHandler("stop", stop_command))
    app.add_handler(CommandHandler("resume", resume_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("mode", mode_command))

    # Language buttons
    app.add_handler(CallbackQueryHandler(callback_handler))

    # Normal translation
    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            translate_text
        )
    )

    logger.info("Translator bot started.")
    logger.info("Current mode: %s", GLOBAL_BOT_MODE)
    logger.info("Admin ID configured: %s", ADMIN_ID != 0)

    app.run_polling(
        allowed_updates=Update.ALL_TYPES
    )


if __name__ == "__main__":
    main()
