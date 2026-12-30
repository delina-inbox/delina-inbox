
import os
import sqlite3
import logging

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_ID = int(os.environ["ADMIN_ID"])
DB_PATH = os.getenv("DB_PATH", "delina.sqlite3")

CHANNEL = "@freetimebydelina"
BOT_LINK = "https://t.me/DelinaMessagesBot"

logging.basicConfig(level=logging.INFO)

MENU = ReplyKeyboardMarkup(
    [
        ["✉️ ارسال پیام"],
        ["🖤 راهنما"],
    ],
    resize_keyboard=True,
)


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
            "DELINA INBOX 🖤\n\n"
            "برای پاسخ به ممبر، روی پیام Reply کن.\n"
            "برای انتشار عکس، عکس رو همین‌جا بفرست."
        )
    else:
        await update.message.reply_text(
            "🖤 DELINA\n\n"
            "حرف‌هات رو بفرست؛\n"
            "اینجا سکوت نمی‌مونه.",
            reply_markup=MENU
        )


async def send_prompt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🖤 منتظرم...\nپیامت رو بفرست.",
        reply_markup=MENU
    )


async def guide(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🖤 راهنمای Delina\n\n"
        "✉️ ارسال پیام رو انتخاب کن.\n"
        "پیامت رو بنویس و بفرست.\n"
        "پاسخ رو همین‌جا دریافت می‌کنی.",
        reply_markup=MENU
    )


async def receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user

    if not message or not user:
        return

    # پنل مدیریت
    if user.id == ADMIN_ID:

        # انتشار عکس در کانال
        if message.photo and not message.reply_to_message:
            photo_id = message.photo[-1].file_id
            caption = message.caption or ""

            context.user_data["pending_photo"] = photo_id
            context.user_data["pending_caption"] = caption

            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "✉️ ارسال پیام به دلینا",
                        url=BOT_LINK
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🚀 انتشار در کانال",
                        callback_data="publish"
                    ),
                    InlineKeyboardButton(
                        "❌ لغو",
                        callback_data="cancel"
                    )
                ]
            ])

            await message.reply_photo(
                photo=photo_id,
                caption=caption or "🖤 پیش‌نمایش انتشار",
                reply_markup=keyboard
            )
            return

        # پاسخ به پیام کاربران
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
                    await message.reply_text("🖤 ارسال شد.")
                except Exception:
                    await message.reply_text("ارسال ناموفق بود.")
        return

    # دریافت پیام کاربران
    username = f"@{user.username}" if user.username else "ندارد"

    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=(
            "🖤 NEW MESSAGE | DELINA\n\n"
            f"نام: {user.full_name}\n"
            f"آیدی: {username}\n"
            f"User ID: {user.id}\n\n"
            "برای پاسخ، روی پیام اصلی Reply کن."
        )
    )

    sent = await context.bot.copy_message(
        chat_id=ADMIN_ID,
        from_chat_id=message.chat_id,
        message_id=message.message_id
    )

    conn = db()
    conn.execute(
        "INSERT OR REPLACE INTO messages VALUES (?, ?)",
        (sent.message_id, user.id)
    )
    conn.commit()
    conn.close()

    await message.reply_text(
        "🖤 پیامت رسید.",
        reply_markup=MENU
    )


async def publish_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    query = update.callback_query
    await query.answer()

    if query.from_user.id != ADMIN_ID:
        await query.answer("اجازه دسترسی نداری.", show_alert=True)
        return

    if query.data == "cancel":
        context.user_data.pop("pending_photo", None)
        context.user_data.pop("pending_caption", None)

        await query.edit_message_caption(
            caption="❌ انتشار لغو شد."
        )
        return

    if query.data == "publish":
        photo_id = context.user_data.get("pending_photo")
        caption = context.user_data.get("pending_caption", "")

        if not photo_id:
            await query.edit_message_caption(
                caption="عکسی برای انتشار پیدا نشد."
            )
            return

        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    "✉️ ارسال پیام به دلینا",
                    url=BOT_LINK
                )
            ]
        ])

        try:
            await context.bot.send_photo(
                chat_id=CHANNEL,
                photo=photo_id,
                caption=caption or None,
                reply_markup=keyboard
            )

            context.user_data.pop("pending_photo", None)
            context.user_data.pop("pending_caption", None)

            await query.edit_message_caption(
                caption="🖤 پست با موفقیت در کانال منتشر شد."
            )

        except Exception as e:
            logging.exception("Publishing failed")
            await query.message.reply_text(
                f"خطا در انتشار: {e}"
            )


def main():
    db().close()

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    app.add_handler(
        MessageHandler(
            filters.Regex("^✉️ ارسال پیام$"),
            send_prompt
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex("^🖤 راهنما$"),
            guide
        )
    )

    app.add_handler(
        CallbackQueryHandler(publish_callback)
    )

    app.add_handler(
        MessageHandler(
            filters.ALL & ~filters.COMMAND,
            receive
        )
    )

    print("Delina Inbox is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
