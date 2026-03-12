import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, ContextTypes,
    MessageHandler, filters, PreCheckoutQueryHandler
)
import sqlite3

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = "8615962411:AAHKFNkTbaaB0y9JItzNUYfT5ofs-rn1agc"

BUY_RATE = 1.3

def init_db():
    conn = sqlite3.connect('stars_bot.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance_stars INTEGER DEFAULT 0,
            balance_rub REAL DEFAULT 0.0,
            stars_balance INTEGER DEFAULT 0,  -- Баланс Stars для пополнения
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            type TEXT,
            stars_count INTEGER,
            amount_rub REAL,
            status TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (user_id)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def get_user_data(user_id):
    conn = sqlite3.connect('stars_bot.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def update_user_balance(user_id, stars_delta=0, rub_delta=0.0, stars_balance_delta=0):
    conn = sqlite3.connect('stars_bot.db')
    cursor = conn.cursor()
    if get_user_data(user_id):
        cursor.execute('''
            UPDATE users
            SET balance_stars = balance_stars + ?,
                balance_rub = balance_rub + ?,
                stars_balance = stars_balance + ?
            WHERE user_id = ?
        ''', (stars_delta, rub_delta, stars_balance_delta, user_id))
    else:
        cursor.execute('''
            INSERT INTO users (user_id, balance_stars, balance_rub, stars_balance)
            VALUES (?, ?, ?, ?)
        ''', (user_id, stars_delta, rub_delta, stars_balance_delta))
    conn.commit()
    conn.close()

def add_transaction(user_id, transaction_type, stars_count, amount_rub):
    conn = sqlite3.connect('stars_bot.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO transactions (user_id, type, stars_count, amount_rub, status)
        VALUES (?, ?, ?, ?, 'completed')
    ''', (user_id, transaction_type, stars_count, amount_rub))
    conn.commit()
    conn.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    if not get_user_data(user_id):
        update_user_balance(user_id, 0, 0.0, 0)

    keyboard = [
        [InlineKeyboardButton("💸 Продать звёзды", callback_data="sell_stars")],
        [InlineKeyboardButton("👛 Мой баланс", callback_data="my_balance")],
        [InlineKeyboardButton("📝 История операций", callback_data="history")],
        [InlineKeyboardButton("⭐ Пополнить звезды для продажи", callback_data="add_stars")]  # Новая кнопка
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    welcome_text = (
        f"Привет, {user.first_name}! 👋\n\n"
        "⭐ <b>Здесь ты можешь продать свои звезды</b> ⭐\n\n"
        f"<b>Курс продажи:</b>\n"
        f"• {BUY_RATE}₽ за звезду"
    )
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode='HTML')

async def show_balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user = get_user_data(user_id)

    if user:
        balance_stars, balance_rub, stars_balance = user[1], user[2], user[3]
        balance_text = (
            f"👛 <b>Ваш баланс:</b>\n\n"
            f"Звёзды для продажи: <b>{balance_stars}</b>\n"
            f"Звезды для пополнения: <b>{stars_balance}</b>\n"  # Новый баланс
            f"Рубли: <b>{balance_rub:.2f}₽</b>"
        )
    else:
        balance_text = "Ошибка: данные о балансе не найдены."

    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(balance_text, reply_markup=reply_markup, parse_mode='HTML')

async def handle_add_stars(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    keyboard = [
        [
            InlineKeyboardButton("10 ⭐", callback_data="add_stars_10"),
            InlineKeyboardButton("50 ⭐", callback_data="add_stars_50")
        ],
        [
            InlineKeyboardButton("100 ⭐", callback_data="add_stars_100"),
            InlineKeyboardButton("500 ⭐", callback_data="add_stars_500")
        ],
        [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    text = "Выберите количество Stars для пополнения:"
    await query.edit_message_text(text, reply_markup=reply_markup)

async def handle_stars_amount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    amount = int(query.data.split('_')[2])

    prices = [LabeledPrice(label=f"Пополнение {amount} Stars", amount=amount)]

    await context.bot.send_invoice(
        chat_id=query.message.chat_id,
        title=f"Пополнение Stars: {amount} ⭐",
        description=f"Пополните баланс на {amount} звёзд",
        payload=f"stars_topup_{amount}",
        provider_token="",
        currency="XTR",
        prices=prices,
        start_parameter="stars-topup",
        need_name=False,
        need_phone_number=False,
        need_email=False,
        need_shipping_address=False,
        is_flexible=False
    )

async def pre_checkout_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    await query.answer(ok=True)

async def successful_payment_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message
    user_id = message.from_user.id

    payload = message.successful_payment.invoice_payload
    amount = int(payload.split('_')[2])

    update_user_balance(user_id, stars_balance_delta=amount)

    add_transaction(user_id, 'topup_stars', amount, 0.0)

    success_text = (
        f"✅ Пополнение успешно завершено!\n\n"
        f"Пополнено: {amount} Stars\n"
        f"Текущий баланс Stars: {get_user_data(user_id)[3]}"
    )

    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await message.reply_text(success_text, reply_markup=reply_markup)

async def show_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    conn = sqlite3.connect('stars_bot.db')
    cursor = conn.cursor()
    cursor.execute(
        'SELECT type, stars_count, amount_rub, created_at FROM transactions WHERE user_id = ? ORDER BY created_at DESC LIMIT 10',
        (user_id,)
    )
    transactions = cursor.fetchall()
    conn.close()

    if transactions:
        history_text = "<b>📝 Последние операции:</b>\n\n"
        for t in transactions:
            if t[0] == 'sell':
                op_type = "Продажа"
                history_text += f"• {op_type}: {t[1]} звёзд — {t[2]:.2f}₽ ({t[3][:16]})\n"
            elif t[0] == 'topup_stars':
                op_type = "Пополнить звезды для продажи"
                history_text += f"• {op_type}: {t[1]} Stars ({t[3][:16]})\n"
    else:
        history_text = "История операций пуста."

    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(history_text, reply_markup=reply_markup, parse_mode='HTML')

async def handle_sell_stars(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    text = "Введите количество звёзд, которое хотите продать:"
    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(text, reply_markup=reply_markup)
    context.user_data['state'] = 'awaiting_sell_count'

async def handle_stars_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    state = context.user_data.get('state')

    if state != 'awaiting_sell_count':
        await start(update, context)
        return

    try:
        stars_count = int(update.message.text.strip())
        if stars_count <= 0:
            await update.message.reply_text("Пожалуйста, введите положительное число звёзд:")
            return

        user = get_user_data(user_id)
        if not user:
            await update.message.reply_text("Ошибка: данные пользователя не найдены. Начните заново /start")
            return

        balance_stars = user[1]

        if balance_stars < stars_count:
            await update.message.reply_text(
                f"❌ Недостаточно звёзд, пополните баланс в меню!\n"
                f"Доступно: {balance_stars} звёзд, запрошено: {stars_count}\n"
                "Выберите меньшее количество."
            )
            return

        amount_rub = stars_count * BUY_RATE

        text = (
            f"💸 <b>Подтверждение продажи</b>\n\n"
            f"Количество: {stars_count} звёзд\n"
            f"Получено: {amount_rub:.2f}₽\n\n"
            "Подтвердите операцию:"
        )
        keyboard = [
            [InlineKeyboardButton("✅ Подтвердить", callback_data=f"confirm_sell_{stars_count}")],
            [InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode='HTML')

    except ValueError:
        await update.message.reply_text("Ошибка: пожалуйста, введите корректное число звёзд:")

async def handle_confirm_sell(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    stars_count = int(query.data.split('_')[2])
    amount_rub = stars_count * BUY_RATE

    update_user_balance(user_id, stars_delta=-stars_count, rub_delta=amount_rub)
    add_transaction(user_id, 'sell', stars_count, amount_rub)

    success_text = (
        f"✅ Продажа завершена!\n\n"
        f"Продано: {stars_count} звёзд\n"
        f"Получено: {amount_rub:.2f}₽"
    )
    keyboard = [[InlineKeyboardButton("◀️ Назад", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(success_text, reply_markup=reply_markup)

async def handle_back_to_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await start_from_query(query, context)

async def start_from_query(query, context):
    """Версия start для вызова из callback‑запроса"""
    user = query.from_user
    keyboard = [
        [InlineKeyboardButton("💸 Продать звёзды", callback_data="sell_stars")],
        [InlineKeyboardButton("👛 Мой баланс", callback_data="my_balance")],
        [InlineKeyboardButton("📝 История операций", callback_data="history")],
        [InlineKeyboardButton("⭐ Пополнить звезды для продажи", callback_data="add_stars")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    welcome_text = (
        f"Привет, {user.first_name}! 👋\n\n"
        "⭐ <b>Здесь ты можешь продать свои звезды по хорошему курсу </b> ⭐\n\n"
        f"<b>Курс продажи:</b>\n"
        f"• {BUY_RATE}₽ за звезду"
    )
    await query.edit_message_text(welcome_text, reply_markup=reply_markup, parse_mode='HTML')

def main():
    application = Application.builder().token(BOT_TOKEN).build()

    # Добавляем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_sell_stars, pattern="^sell_stars$"))
    application.add_handler(CallbackQueryHandler(show_balance, pattern="^my_balance$"))
    application.add_handler(CallbackQueryHandler(show_history, pattern="^history$"))
    application.add_handler(CallbackQueryHandler(handle_add_stars, pattern="^add_stars$"))
    application.add_handler(CallbackQueryHandler(handle_stars_amount, pattern=r"^add_stars_\d+$"))
    application.add_handler(CallbackQueryHandler(handle_confirm_sell, pattern=r"^confirm_sell_\d+$"))
    application.add_handler(CallbackQueryHandler(handle_back_to_main, pattern="^back_to_main$"))

    application.add_handler(PreCheckoutQueryHandler(pre_checkout_handler))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_handler))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_stars_input))

    print("Бот запущен...")
    try:
        application.run_polling()
    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {e}")

if __name__ == '__main__':
    main()