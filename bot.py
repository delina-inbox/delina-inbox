
import os
import sqlite3
import logging

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])
DB_PATH = os.getenv("DB_PATH", "delina.sqlite3")

logging.basicConfig(level=logging.INFO)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            admin_message_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL
        )
    """)
    return conn


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    if user.id == ADMIN_ID:
        await update.message.reply_text(
            "Welcome to Delina Inbox 🖤\n"
            "برای پاسخ به ممبر، روی پیام دریافتی Reply کن."
        )
    else:
        await update.message.reply_text(
            "Welcome to Delina 🖤\n\n"
            "پیامت رو بفرست تا به Delina منتقل بشه.\n"
            "نام و آیدی تلگرامت برای مدیر ربات نمایش داده می‌شه."
        )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Your Telegram ID: {update.effective_user.id}"
    )


async def receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user

    if not message or not user:
        return

    # Admin replies to a received message
    if user.id == ADMIN_ID:
        if message.reply_to_message:
            conn = db()
            result = conn.execute(
                "SELECT user_id FROM messages WHERE admin_message_id = ?",
                (message.reply_to_message.message_id,)
            ).fetchone()
            conn.close()

            if result:
                try:
                    await context.bot.copy_message(
                        chat_id=result[0],
                        from_chat_id=message.chat_id,
                        message_id=message.message_id
                    )
                    await message.reply_text("پیامت ارسال شد 🖤")
                except Exception:
                    await message.reply_text("ارسال پیام ناموفق بود.")
        return

    # Send sender information to admin
    username = f"@{user.username}" if user.username else "ندارد"
    full_name = user.full_name

    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            "📩 پیام جدید در DÉL INBOX\n\n"
            f"نام: {full_name}\n"
            f"Username: {username}\n"
            f"User ID: {user.id}\n\n"
            "برای پاسخ، روی پیام اصلی زیر Reply کن."
        )
    )

    # Copy original message to admin
    sent = await context.bot.copy_message(
        chat_id=ADMIN_ID,
        from_chat_id=message.chat_id,
        message_id=message.message_id
    )

    # Save reply mapping
    conn = db()
    conn.execute(
        "INSERT OR REPLACE INTO messages VALUES (?, ?)",
        (sent.message_id, user.id)
    )
    conn.commit()
    conn.close()

    await message.reply_text("پیامت به Delina رسید 🖤")


def main():
    db().close()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(
        MessageHandler(filters.ALL & ~filters.COMMAND, receive)
    )

    print("Delina Inbox is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
