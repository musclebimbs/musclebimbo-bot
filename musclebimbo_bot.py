import logging
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import (
    Application, CommandHandler, MessageHandler, filters,
    ContextTypes, ConversationHandler, CallbackQueryHandler, PreCheckoutQueryHandler
)

# ================== НАСТРОЙКИ ==================
BOT_TOKEN = "9299874686:AAE7EsjKrKyCn12i6ay6Ux4gjOOsLz3CkOw"
OWNER_CHAT_ID = 184123770

# Для оплаты (замени на свои данные провайдера)
PROVIDER_TOKEN = "YOUR_PROVIDER_TOKEN"  # Токен от ЮKassa / Stripe и т.д.
PAYMENT_TITLE = "Онлайн-ведение"
PAYMENT_DESCRIPTION = "Индивидуальное ведение"
PAYMENT_PRICE = 10000  # в рублях (для ЮKassa обычно в копейках * 100)

# Состояния опроса
NAME, WHY, GOALS, RATING, LIKED, DISLIKED, STOPPED, FORMAT, WISHES = range(9)

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# ================== МЕНЮ ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📝 Обратная связь", callback_data="feedback")],
        [InlineKeyboardButton("💳 Оплатить ведение", callback_data="pay")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Привет.\n\n"
        "Сделала короткий опрос — 9 вопросов, полностью анонимно.\n"
        "Хочу понять, что тебе реально помогает, а что можно сделать лучше.\n\n"
        "Выбирай:",
        reply_markup=reply_markup
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "feedback":
        await query.message.reply_text(
            "Как тебя зовут? (можно пропустить, напиши «-»)",
            reply_markup=ReplyKeyboardRemove()
        )
        return NAME
    elif query.data == "pay":
        await send_invoice(update, context)
        return ConversationHandler.END

# ================== ОПРОС ==================
async def name(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["name"] = update.message.text
    await update.message.reply_text("Почему ты выбрал(а) меня как тренера?")
    return WHY

async def why(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["why"] = update.message.text
    keyboard = [
        ["Похудеть", "Набрать мышечную массу"],
        ["Научиться есть", "Боли / травмы"],
        ["«Делай что хочешь»", "Внедрить спорт в жизнь"],
        ["Другое"]
    ]
    await update.message.reply_text(
        "Какой был запрос?",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return GOALS

async def goals(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["goals"] = update.message.text
    keyboard = [[str(i)] for i in range(1, 11)]
    await update.message.reply_text(
        "От 1 до 10, как оценишь мою работу?",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return RATING

async def rating(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["rating"] = update.message.text
    await update.message.reply_text("Что понравилось в работе?", reply_markup=ReplyKeyboardRemove())
    return LIKED

async def liked(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["liked"] = update.message.text
    await update.message.reply_text("Что не понравилось?")
    return DISLIKED

async def disliked(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["disliked"] = update.message.text
    await update.message.reply_text("Если присматривалась — что останавливало? (можно «-»)")
    return STOPPED

async def stopped(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["stopped"] = update.message.text
    keyboard = [
        ["Онлайн", "Созвоны"],
        ["Питание", "Офлайн в UrbanFit"],
        ["Muscle Bimbo Club", "Свой вариант"]
    ]
    await update.message.reply_text(
        "Какой у нас был формат работы?",
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    )
    return FORMAT

async def format_work(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["format"] = update.message.text
    await update.message.reply_text("Любые пожелания, мысли, претензии", reply_markup=ReplyKeyboardRemove())
    return WISHES

async def wishes(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data["wishes"] = update.message.text
    data = context.user_data

    message = (
        f"📝 Новый отзыв\n\n"
        f"👤 Имя: {data.get('name', '—')}\n\n"
        f"1. Почему выбрал(а):\n{data.get('why', '—')}\n\n"
        f"2. Запрос:\n{data.get('goals', '—')}\n\n"
        f"3. Оценка: {data.get('rating', '—')}/10\n\n"
        f"4. Что понравилось:\n{data.get('liked', '—')}\n\n"
        f"5. Что не понравилось:\n{data.get('disliked', '—')}\n\n"
        f"6. Что останавливало:\n{data.get('stopped', '—')}\n\n"
        f"7. Формат работы:\n{data.get('format', '—')}\n\n"
        f"8. Пожелания:\n{data.get('wishes', '—')}"
    )

    await context.bot.send_message(chat_id=OWNER_CHAT_ID, text=message)
    await update.message.reply_text("Спасибо. Отзыв отправлен.")
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Опрос отменён.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

# ================== ОПЛАТА ==================
async def send_invoice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    prices = [LabeledPrice("Онлайн-ведение", PAYMENT_PRICE * 100)]  # в копейках

    await context.bot.send_invoice(
        chat_id=chat_id,
        title=PAYMENT_TITLE,
        description=PAYMENT_DESCRIPTION,
        payload="payment-payload",
        provider_token=PROVIDER_TOKEN,
        currency="RUB",
        prices=prices,
        start_parameter="pay"
    )

async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    await query.answer(ok=True)

async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Оплата прошла успешно. Спасибо!")
    # Можно уведомить тебя
    await context.bot.send_message(
        chat_id=OWNER_CHAT_ID,
        text=f"💰 Новая оплата от {update.effective_user.full_name} (@{update.effective_user.username})"
    )

# ================== ЗАПУСК ==================
def main():
    application = Application.builder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(button_handler, pattern="^(feedback|pay)$")
        ],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, name)],
            WHY: [MessageHandler(filters.TEXT & ~filters.COMMAND, why)],
            GOALS: [MessageHandler(filters.TEXT & ~filters.COMMAND, goals)],
            RATING: [MessageHandler(filters.TEXT & ~filters.COMMAND, rating)],
            LIKED: [MessageHandler(filters.TEXT & ~filters.COMMAND, liked)],
            DISLIKED: [MessageHandler(filters.TEXT & ~filters.COMMAND, disliked)],
            STOPPED: [MessageHandler(filters.TEXT & ~filters.COMMAND, stopped)],
            FORMAT: [MessageHandler(filters.TEXT & ~filters.COMMAND, format_work)],
            WISHES: [MessageHandler(filters.TEXT & ~filters.COMMAND, wishes)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    application.add_handler(conv_handler)
    application.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    application.run_polling()

if __name__ == "__main__":
    main()
