# bot.py
import os
import logging
import asyncio
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from utils import next_n_days, format_date, generate_slots_for_day
import db

load_dotenv()
TOKEN = os.getenv('TELEGRAM_TOKEN')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'adminpass')
ADMIN_TELEGRAM_ID = os.getenv('ADMIN_TELEGRAM_ID')

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# simple in-memory user states (for flow)
USER_STATE = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("احجز موعد 📝", url="https://your-barber-app.netlify.app")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("أهلاً بك! احجز موعدك الآن 👇", reply_markup=reply_markup)

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("أوامر: /book لحجز موعد, /mybookings لعرض حجوزاتك, /admin للدخول كحلاق (خاص)")

async def book_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # show next 7 days
    days = next_n_days(7)
    keyboard = []
    for d in days:
        keyboard.append([InlineKeyboardButton(format_date(d), callback_data=f"day:{format_date(d)}")])
    keyboard.append([InlineKeyboardButton("إلغاء", callback_data="cancel")])
    await update.message.reply_text("اختر اليوم:", reply_markup=InlineKeyboardMarkup(keyboard))

async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = query.from_user.id

    if data == 'cancel':
        await query.edit_message_text('تم الإلغاء.')
        return

    if data.startswith('day:'):
        date = data.split(':',1)[1]
        # show available slots for that date by checking DB
        all_slots = generate_slots_for_day(9, 18) # 9-17 -> 9 slots
        booked = await db.get_bookings_for_date(date)
        taken = set()
        if booked:
            for r in booked:
                # r is a tuple matching table columns; date stored at index 4, start_time index 5
                taken.add((r[4], r[5]))
        keyboard = []
        for s,e in all_slots:
            if (date, s) in taken:
                text = f"{s} - مشغول"
                keyboard.append([InlineKeyboardButton(text, callback_data='noop')])
            else:
                keyboard.append([InlineKeyboardButton(s, callback_data=f"slot:{date}|{s}")])
        keyboard.append([InlineKeyboardButton('رجوع', callback_data='back_to_days')])
        await query.edit_message_text(f"المواعيد المتاحة لـ {date}", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    if data == 'back_to_days':
        days = next_n_days(7)
        keyboard = []
        for d in days:
            keyboard.append([InlineKeyboardButton(format_date(d), callback_data=f"day:{format_date(d)}")])
        keyboard.append([InlineKeyboardButton("إلغاء", callback_data="cancel")])
        await query.edit_message_text("اختر اليوم:", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    if data.startswith('slot:'):
        _, rest = data.split(':',1)
        date, start = rest.split('|')
        end_hour = int(start.split(':')[0]) + 1
        end = f"{end_hour:02d}:00"
        # save provisional in memory
        USER_STATE[user_id] = {'date':date, 'start':start, 'end':end}
        text = f"تفاصيل الحجز:\nتاريخ: {date}\nمن: {start}\nإلى: {end}\n\nأرسل اسمك الآن (ثم سيطلب رقم هاتفك) أو اضغط إلغاء." 
        await query.edit_message_text(text)
        return

    if data == 'noop':
        await query.answer('هذا الموعد محجوز')
        return


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    text = update.message.text
    # handle simple flow: after selecting slot, expect name, then phone, then comment, then confirm
    if user_id in USER_STATE and 'customer_name' not in USER_STATE[user_id]:
        USER_STATE[user_id]['customer_name'] = text.strip()
        await update.message.reply_text('حلو. الآن أرسل رقم الهاتف:')
        return
    if user_id in USER_STATE and 'phone' not in USER_STATE[user_id]:
        USER_STATE[user_id]['phone'] = text.strip()
        await update.message.reply_text('إذا عندك تعليق ارسله الآن، وإذا لا ارسل -لا-')
        return
    if user_id in USER_STATE and 'comment' not in USER_STATE[user_id]:
        comment = text.strip()
        if comment == '-لا-':
            comment = ''
        USER_STATE[user_id]['comment'] = comment
        # show summary and ask confirm
        st = USER_STATE[user_id]
        summary = f"تفاصيل الحجز:\nالاسم: {st['customer_name']}\nالهاتف: {st['phone']}\nتاريخ: {st['date']}\nالوقت: {st['start']} - {st['end']}\nتعليق: {st['comment'] or '-'}"
        keyboard = [[InlineKeyboardButton('تأكيد', callback_data='confirm_booking')],[InlineKeyboardButton('إلغاء', callback_data='cancel')]]
        await update.message.reply_text(summary, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    await update.message.reply_text('أمر غير مفهوم. اكتب /book للحجز.')


async def confirm_booking_cb(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    if user_id not in USER_STATE:
        await query.edit_message_text('لا يوجد حجز قيد الانشاء.')
        return
    st = USER_STATE[user_id]
    booking = {
        'user_id': user_id,
        'customer_name': st['customer_name'],
        'phone': st['phone'],
        'date': st['date'],
        'start_time': st['start'],
        'end_time': st['end'],
        'comment': st.get('comment',''),
        'status': 'confirmed'
    }
    await db.add_booking(booking)
    await query.edit_message_text('تم تأكيد الحجز! شكرًا لك.')
    # clear state
    USER_STATE.pop(user_id, None)


# --- Admin flows (simple password based) ---
async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # start admin login flow
    await update.message.reply_text('ادخل كلمة مرور الحلاق:')
    USER_STATE[update.message.from_user.id] = {'admin_login_pending': True}

async def admin_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if user_id in USER_STATE and USER_STATE[user_id].get('admin_login_pending'):
        pwd = update.message.text.strip()
        if pwd == ADMIN_PASSWORD:
            USER_STATE[user_id] = {'is_admin': True}
            await update.message.reply_text('تم الدخول كـحلاق. استخدم /list لحجزات اليوم أو /all لحصر كل الحجوزات.')
        else:
            USER_STATE.pop(user_id, None)
            await update.message.reply_text('كلمة المرور غير صحيحة.')

async def list_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if not (USER_STATE.get(user_id) and USER_STATE[user_id].get('is_admin')):
        await update.message.reply_text('غير مسموح. استخدم /admin للدخول.')
        return
    # list next 7 days bookings
    days = next_n_days(7)
    text = 'الحجوزات القادمة:\n'
    for d in days:
        rows = await db.get_bookings_for_date(format_date(d))
        if rows:
            for r in rows:
                text += f"ID:{r[0]} | {r[3]} {r[4]}-{r[5]} | {r[2]} | {r[6]} | status:{r[8]}\n"
    await update.message.reply_text(text or 'لا توجد حجوزات.')

async def all_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if not (USER_STATE.get(user_id) and USER_STATE[user_id].get('is_admin')):
        await update.message.reply_text('غير مسموح. استخدم /admin للدخول.')
        return
    rows = await db.list_all_bookings()
    text = ''
    for r in rows:
        text += f"ID:{r[0]} | {r[3]} {r[4]}-{r[5]} | {r[2]} | {r[6]} | status:{r[8]}\n"
    await update.message.reply_text(text or 'لا توجد حجوزات.')

async def cancel_booking_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if not (USER_STATE.get(user_id) and USER_STATE[user_id].get('is_admin')):
        await update.message.reply_text('غير مسموح. استخدم /admin للدخول.')
        return
    args = context.args
    if not args:
        await update.message.reply_text('استخدم /cancel_booking <booking_id>')
        return
    bid = int(args[0])
    booking = await db.get_booking_by_id(bid)
    if not booking:
        await update.message.reply_text('غير موجود')
        return
    # mark cancelled
    await db.update_booking_status(bid, 'cancelled')
    await update.message.reply_text('تم إلغاء الحجز.')
    # notify user
    try:
        client_id = booking[1]
        await context.bot.send_message(client_id, f"حجزك بتاريخ {booking[3]} {booking[4]} تم إلغاؤه من قبل الحلاق.")
    except Exception as e:
        logger.error('failed to notify user: %s', e)

async def edit_booking_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    if not (USER_STATE.get(user_id) and USER_STATE[user_id].get('is_admin')):
        await update.message.reply_text('غير مسموح. استخدم /admin للدخول.')
        return
    args = context.args
    if len(args) < 4:
        await update.message.reply_text('استخدم /edit_booking <id> <YYYY-MM-DD> <HH:MM> <HH:MM>')
        return
    bid = int(args[0])
    date = args[1]
    start = args[2]
    end = args[3]
    booking = await db.get_booking_by_id(bid)
    if not booking:
        await update.message.reply_text('غير موجود')
        return
    await db.update_booking_times(bid, date, start, end)
    await update.message.reply_text('تم تعديل الحجز.')
    try:
        client_id = booking[1]
        await context.bot.send_message(client_id, f"حجزك تم تعديله. التاريخ: {date} من {start} إلى {end}")
    except Exception as e:
        logger.error('failed to notify user: %s', e)

def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler('start', start))
    app.add_handler(CommandHandler('help', help_cmd))
    app.add_handler(CommandHandler('book', book_cmd))
    app.add_handler(CallbackQueryHandler(callback_handler))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), message_handler))

    # admin
    app.add_handler(CommandHandler('admin', admin_cmd))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), admin_message_handler), group=1)
    app.add_handler(CommandHandler('list', list_cmd))
    app.add_handler(CommandHandler('all', all_cmd))
    app.add_handler(CommandHandler('cancel_booking', cancel_booking_cmd))
    app.add_handler(CommandHandler('edit_booking', edit_booking_cmd))
    app.add_handler(CallbackQueryHandler(confirm_booking_cb, pattern='confirm_booking'))

    print('Bot started...')
    app.run_polling()


if __name__ == "__main__":
    main()
