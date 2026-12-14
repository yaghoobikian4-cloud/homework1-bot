
import os
import sqlite3
import logging

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# تنظیمات ربات
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = 5114047980
ADMIN_ID = 8871777652
ADMINS = {OWNER_ID, ADMIN_ID}

CHANNEL = "@mjafaryzade97"
CHANNEL_LINK = "https://t.me/mjafaryzade97"

DB_FILE = "users.db"

logging.basicConfig(level=logging.INFO)


# ساخت پایگاه داده
def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                banned INTEGER DEFAULT 0
            )
        """)


def save_user(user_id):
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
            (user_id,)
        )


def banned(user_id):
    with sqlite3.connect(DB_FILE) as conn:
        result = conn.execute(
            "SELECT banned FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()
    return bool(result and result[0])


def set_ban(user_id, value):
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
            (user_id,)
        )
        conn.execute(
            "UPDATE users SET banned=? WHERE user_id=?",
            (int(value), user_id)
        )


def is_admin(user_id):
    return user_id in ADMINS


# بررسی عضویت کانال
async def check_membership(user_id, context):
    if is_admin(user_id):
        return True

    try:
        member = await context.bot.get_chat_member(
            CHANNEL, user_id
        )
        return member.status in (
            "member", "administrator", "creator"
        )
    except Exception:
        return False


async def gate(update, context):
    user_id = update.effective_user.id

    if await check_membership(user_id, context):
        return True

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(
            "عضویت در کانال 📢",
            url=CHANNEL_LINK
        )],
        [InlineKeyboardButton(
            "بررسی عضویت ✅",
            callback_data="check_join"
        )]
    ])

    await update.effective_message.reply_text(
        "برای استفاده از ربات ابتدا عضو کانال شو:",
        reply_markup=keyboard
    )
    return False


# صفحه اصلی
def main_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("📤 ارسال تکالیف")]],
        resize_keyboard=True
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    save_user(user_id)

    if banned(user_id):
        await update.message.reply_text(
            "دسترسی شما به ربات مسدود شده است."
        )
        return

    if not await gate(update, context):
        return

    await update.message.reply_text(
        "سلام! به ربات دریافت تکالیف خوش آمدی 🌷\n"
        "برای ارسال تکالیفت روی دکمه زیر بزن.",
        reply_markup=main_keyboard()
    )


# دکمه بررسی عضویت
async def check_join(update, context):
    query = update.callback_query
    await query.answer()

    if await check_membership(
        query.from_user.id, context
    ):
        await query.edit_message_text(
            "عضویت شما تأیید شد ✅\n"
            "حالا به ربات برگرد و ارسال تکالیف رو بزن."
        )
    else:
        await query.answer(
            "هنوز عضو کانال نشده‌ای!",
            show_alert=True
        )


# شروع ارسال تکالیف
async def begin_submission(update, context):
    context.user_data["submission"] = {
        "files": [],
        "step": "files"
    }

    await update.message.reply_text(
        "عکس‌ها یا فایل‌های تکلیفت رو بفرست.\n"
        "می‌تونی چند فایل ارسال کنی.\n\n"
        "وقتی تمام شد، کلمه «تمام» رو بفرست."
    )


# دریافت عکس و فایل
async def receive_file(update, context):
    user_id = update.effective_user.id
    save_user(user_id)

    if banned(user_id):
        await update.message.reply_text(
            "دسترسی شما مسدود شده است."
        )
        return

    if not await gate(update, context):
        return

    if context.user_data.get("broadcast_waiting") and is_admin(user_id):
        await broadcast_message(update, context)
        return

    sub = context.user_data.get("submission")

    if not sub or sub["step"] != "files":
        await update.message.reply_text(
            "ابتدا روی دکمه ارسال تکالیف بزن."
        )
        return

    message = update.message

    if message.photo:
        sub["files"].append(("photo", message.photo[-1].file_id))
    elif message.document:
        sub["files"].append(("document", message.document.file_id))
    elif message.video:
        sub["files"].append(("video", message.video.file_id))
    elif message.audio:
        sub["files"].append(("audio", message.audio.file_id))

    await message.reply_text(
        "فایل دریافت شد ✅\n"
        "اگر فایل دیگری داری بفرست؛ اگر تمام شد بنویس «تمام»."
    )


# دریافت اطلاعات دانش‌آموز
async def receive_text(update, context):
    user_id = update.effective_user.id
    text = update.message.text.strip()

    save_user(user_id)

    if banned(user_id):
        await update.message.reply_text(
            "دسترسی شما مسدود شده است."
        )
        return

    if not await gate(update, context):
        return

    if context.user_data.get("broadcast_waiting") and is_admin(user_id):
        await broadcast_message(update, context)
        return

    if text == "📤 ارسال تکالیف":
        await begin_submission(update, context)
        return

    sub = context.user_data.get("submission")

    if not sub:
        await update.message.reply_text(
            "برای شروع روی «📤 ارسال تکالیف» بزن."
        )
        return

    if text == "تمام" and sub["step"] == "files":
        if not sub["files"]:
            await update.message.reply_text(
                "هنوز فایلی نفرستادی!"
            )
            return

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("دهم", callback_data="grade_دهم"),
            InlineKeyboardButton("یازدهم", callback_data="grade_یازدهم"),
            InlineKeyboardButton("دوازدهم", callback_data="grade_دوازدهم"),
        ]])

        await update.message.reply_text(
            "پایه تحصیلی‌ات رو انتخاب کن:",
            reply_markup=keyboard
        )
        return

    if sub["step"] == "school":
        sub["school"] = text
        sub["step"] = "name"

        await update.message.reply_text(
            "حالا نام و نام خانوادگی‌ات رو وارد کن:"
        )
        return

    if sub["step"] == "name":
        sub["name"] = text
        await send_homework(update, context)
        return


# انتخاب پایه
async def choose_grade(update, context):
    query = update.callback_query
    await query.answer()

    sub = context.user_data.get("submission")

    if not sub:
        await query.edit_message_text(
            "فرایند ارسال منقضی شده؛ دوباره شروع کن."
        )
        return

    sub["grade"] = query.data.replace("grade_", "")
    sub["step"] = "school"

    await query.edit_message_text(
        "نام مدرسه‌ات رو وارد کن:"
    )


# ارسال تکالیف برای مدیران
async def send_homework(update, context):
    sub = context.user_data["submission"]
    user = update.effective_user

    caption = (
        "📥 تکلیف جدید دریافت شد\n\n"
        f"👤 نام: {sub['name']}\n"
        f"🏫 مدرسه: {sub['school']}\n"
        f"🎓 پایه: {sub['grade']}\n"
        f"🆔 شناسه: {user.id}\n"
        f"🔗 نام کاربری: @{user.username or 'ندارد'}"
    )

    for admin in ADMINS:
        try:
            await context.bot.send_message(
                admin, caption
            )

            for kind, file_id in sub["files"]:
                if kind == "photo":
                    await context.bot.send_photo(admin, file_id)
                elif kind == "document":
                    await context.bot.send_document(admin, file_id)
                elif kind == "video":
                    await context.bot.send_video(admin, file_id)
                elif kind == "audio":
                    await context.bot.send_audio(admin, file_id)

        except Exception as error:
            logging.warning(
                "ارسال به مدیر ناموفق بود: %s", error
            )

    context.user_data.pop("submission", None)

    await update.effective_message.reply_text(
        "تکالیفت با موفقیت ارسال شد ✅\n"
        "ممنون از شما 🌷",
        reply_markup=main_keyboard()
    )


# پیام همگانی
async def broadcast(update, context):
    if not is_admin(update.effective_user.id):
        return

    context.user_data["broadcast_waiting"] = True

    await update.message.reply_text(
        "حالا متن، عکس، ویدئو یا فایل موردنظر رو بفرست.\n"
        "برای لغو دستور /cancel رو بزن."
    )


async def broadcast_message(update, context):
    context.user_data.pop("broadcast_waiting", None)

    with sqlite3.connect(DB_FILE) as conn:
        users = conn.execute(
            "SELECT user_id FROM users WHERE banned=0"
        ).fetchall()

    success = 0

    for row in users:
        try:
            await update.effective_message.copy(
                chat_id=row[0]
            )
            success += 1
        except Exception:
            pass

    await update.effective_message.reply_text(
        f"پیام همگانی برای {success} نفر ارسال شد."
    )


# بن و آن‌بن
async def ban_user(update, context):
    if not is_admin(update.effective_user.id):
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "روش استفاده:\n/ban USER_ID"
        )
        return

    target = int(context.args[0])
    set_ban(target, True)

    await update.message.reply_text(
        f"کاربر {target} مسدود شد."
    )


async def unban_user(update, context):
    if not is_admin(update.effective_user.id):
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "روش استفاده:\n/unban USER_ID"
        )
        return

    target = int(context.args[0])
    set_ban(target, False)

    await update.message.reply_text(
        f"مسدودی کاربر {target برداشته شد."
    )


# لغو عملیات
async def cancel(update, context):
    context.user_data.pop("broadcast_waiting", None)
    context.user_data.pop("submission", None)

    await update.message.reply_text(
        "عملیات لغو شد."
    )


# آمار کاربران
async def stats(update, context):
    if not is_admin(update.effective_user.id):
        return

    with sqlite3.connect(DB_FILE) as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]

        blocked = conn.execute(
            "SELECT COUNT(*) FROM users WHERE banned=1"
        ).fetchone()[0]

    await update.message.reply_text(
        f"👥 تعداد کاربران: {total}\n"
        f"🚫 کاربران مسدود: {blocked}"
    )


# اجرای ربات
def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN تنظیم نشده است.")

    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("broadcast", broadcast))
    app.add_handler(CommandHandler("ban", ban_user))
    app.add_handler(CommandHandler("unban", unban_user))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("stats", stats))

    app.add_handler(
        CallbackQueryHandler(check_join, pattern="^check_join$")
    )
    app.add_handler(
        CallbackQueryHandler(choose_grade, pattern="^grade_")
    )

    app.add_handler(
        MessageHandler(
            filters.PHOTO | filters.Document.ALL |
            filters.VIDEO | filters.AUDIO,
            receive_file
        )
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            receive_text
        )
    )

    print("ربات روشن شد!")
    app.run_polling()


if __name__ == "__main__":
    main()
