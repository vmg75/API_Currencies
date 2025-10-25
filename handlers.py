"""
Message and command handlers for the Telegram bot
"""
import logging
from typing import Optional, Dict, Any
from datetime import datetime
from functools import wraps

import telebot
from telebot import types

from config import TELEGRAM_TOKEN
from models import User, Trip, Expense
from db import (
    init_db , get_user_by_telegram_id, create_user, approve_user, deny_user,
    get_active_trip, get_user_trips, create_trip, update_trip_rate,
    set_active_trip, add_expense, get_trip_expenses, delete_expense, update_trip_balance
)
from keyboards import (
    get_main_menu_keyboard, get_rate_confirmation_keyboard,
    get_rate_change_confirmation_keyboard, get_expense_confirmation_keyboard, 
    get_trips_keyboard, get_expense_history_keyboard, get_admin_approval_keyboard,
    get_back_keyboard, get_cancel_keyboard, get_balance_keyboard, get_top_up_currency_keyboard
)
from utils import get_currency_code, format_amount, is_admin
from currency_api import get_currency_conversion

logger = logging.getLogger(__name__)

# Initialize bot
bot = telebot.TeleBot(TELEGRAM_TOKEN)

# User states for conversation flow
user_states: Dict[int, Dict[str, Any]] = {}


def require_approval(func):
    """Decorator to check user approval before processing commands"""
    @wraps(func)
    def wrapper(message):
        user_id = message.from_user.id
        username = message.from_user.username
        
        # Get or create user
        user = get_user_by_telegram_id(user_id)
        ### logger.info(f"User lookup result for {user_id}: {user}")
        if not user:
            user = create_user(user_id, username)
            logger.info(f"Created user for {user_id}: {user}")
            if not user:
                bot.reply_to(message, "Ошибка при создании пользователя. Попробуйте позже.")
                return
        
        # Check if user is approved
        if not user.approved:
            # Notify admins about new user (only once)
            if user_id not in user_states.get("pending_admin_notified", set()):
                for admin_id in admin_ids_cache:
                    try:
                        keyboard = get_admin_approval_keyboard(user_id, username)
                        bot.send_message(
                            admin_id,
                            f"Новый пользователь @{username or 'unknown'} (ID: {user_id}) хочет использовать бота. Разрешить?",
                            reply_markup=keyboard
                        )
                    except Exception as e:
                        logger.error(f"Error notifying admin {admin_id}: {e}")
                
                user_states.setdefault("pending_admin_notified", set()).add(user_id)
            
            bot.reply_to(
                message,
                "Ваш запрос отправлен администраторам. Ожидайте одобрения."
            )
            return
        
        # User is approved, proceed with command
        return func(message)
    
    return wrapper


@bot.message_handler(commands=['start'])
@require_approval
def start_command(message):
    """Handle /start command"""
    welcome_text = """
*🛫 Добро пожаловать в Traveler Wallet Bot!*

Этот бот поможет вам:
• 💰 Управлять валютами в путешествиях
• 📊 Учитывать расходы
• 📈 Отслеживать баланс
• 📋 Хранить историю трат

Выберите действие:
    """
    user =get_user_by_telegram_id(message.from_user.id)
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    if not user.approved:
        bot.reply_to(message, "Ваш запрос отправлен администраторам. Ожидайте одобрения.")
        return
    
    bot.reply_to(message, welcome_text, parse_mode='Markdown', reply_markup=get_main_menu_keyboard())


@bot.message_handler(commands=['newtrip'])
@require_approval
def newtrip_command(message):
    """Handle /newtrip command"""
    start_new_trip(message)


@bot.message_handler(commands=['switch'])
@require_approval
def switch_command(message):
    """Handle /switch command"""
    show_my_trips(message)


@bot.message_handler(commands=['balance'])
@require_approval
def balance_command(message):
    """Handle /balance command"""
    show_balance(message)


@bot.message_handler(commands=['history'])
@require_approval
def history_command(message):
    """Handle /history command"""
    show_history(message)


@bot.message_handler(commands=['setrate'])
@require_approval
def setrate_command(message):
    """Handle /setrate command"""
    start_set_rate(message)


@bot.callback_query_handler(func=lambda call: call.data == 'new_trip')
@require_approval
def callback_new_trip(call):
    """Handle new trip callback"""
    logger.info(f"Callback from user: {call.from_user.id}")
    logger.info(f"Callback message from_user: {call.message.from_user.id}")
    
    # Создаем фиктивное сообщение с правильным пользователем
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    start_new_trip(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'my_trips')
@require_approval
def callback_my_trips(call):
    """Handle my trips callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    show_my_trips(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'balance')
@require_approval
def callback_balance(call):
    """Handle balance callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    show_balance(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'history')
@require_approval
def callback_history(call):
    """Handle history callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    show_history(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'set_rate')
@require_approval
def callback_set_rate(call):
    """Handle set rate callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    start_set_rate(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'back_to_main')
@require_approval
def callback_back_to_main(call):
    """Handle back to main callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    start_command(fake_message)


def start_new_trip(message):
    """Start new trip creation process"""
    user_id = message.from_user.id
    user_states[user_id] = {'step': 'home_country'}
    
    logger.info(f"Starting new trip creation process for user {user_id}")
    logger.info(f"Message from_user: {message.from_user}")
    logger.info(f"User states: {user_states}")
    
    bot.reply_to(
        message,
        "🛫 *Создание нового путешествия*\n\nВведите страну отправления (например: Россия, USD, Рубль):",
        parse_mode='Markdown',
        reply_markup=get_cancel_keyboard()
    )


def start_set_rate(message):
    """Start rate change process"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.reply_to(
            message,
            "У вас нет активного путешествия. Сначала создайте путешествие командой /newtrip",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    # Запрашиваем актуальный курс
    bot.reply_to(message, "🔄 Запрашиваю актуальный курс...")
    
    try:
        # Получаем актуальный курс через API
        logger.info(f"Requesting rate for {trip.home_currency} -> {trip.dest_currency}")
        api_data = get_currency_conversion(trip.home_currency, trip.dest_currency, 1)
        
        if api_data and api_data.get('result') == 'success':
            current_rate = api_data.get('conversion_rate', 0)
            
            if current_rate > 0:
                # Сохраняем актуальный курс в состоянии пользователя
                user_states[user_id] = {
                    'step': 'rate_confirmation',
                    'suggested_rate': current_rate,
                    'trip_id': trip.id
                }
                
                bot.reply_to(
                    message,
                    f"💱 *Изменение курса*\n\n"
                    f"Текущий курс: 1 {trip.home_currency} = {trip.rate} {trip.dest_currency}\n"
                    f"Актуальный курс: 1 {trip.home_currency} = {current_rate} {trip.dest_currency}\n\n"
                    f"Хотите использовать актуальный курс?",
                    parse_mode='Markdown',
                    reply_markup=get_rate_change_confirmation_keyboard()
                )
            else:
                # Если не удалось получить курс, переходим к ручному вводу
                user_states[user_id] = {'step': 'new_rate'}
                bot.reply_to(
                    message,
                    f"💱 *Изменение курса*\n\n"
                    f"Текущий курс: 1 {trip.home_currency} = {trip.rate} {trip.dest_currency}\n\n"
                    f"❌ Не удалось получить актуальный курс.\n"
                    f"Введите новый курс вручную:",
                    parse_mode='Markdown',
                    reply_markup=get_cancel_keyboard()
                )
        else:
            # Если API не работает, переходим к ручному вводу
            user_states[user_id] = {'step': 'new_rate'}
            bot.reply_to(
                message,
                f"💱 *Изменение курса*\n\n"
                f"Текущий курс: 1 {trip.home_currency} = {trip.rate} {trip.dest_currency}\n\n"
                f"❌ Не удалось получить актуальный курс.\n"
                f"Введите новый курс вручную:",
                parse_mode='Markdown',
                reply_markup=get_cancel_keyboard()
            )
            
    except Exception as e:
        logger.error(f"Error getting current rate: {e}")
        # В случае ошибки переходим к ручному вводу
        user_states[user_id] = {'step': 'new_rate'}
        bot.reply_to(
            message,
            f"💱 *Изменение курса*\n\n"
            f"Текущий курс: 1 {trip.home_currency} = {trip.rate} {trip.dest_currency}\n\n"
            f"❌ Ошибка при получении актуального курса.\n"
            f"Введите новый курс вручную:",
            parse_mode='Markdown',
            reply_markup=get_cancel_keyboard()
        )


def show_my_trips(message):
    """Show user's trips"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    
    trips = get_user_trips(user.id)
    if not trips:
        bot.reply_to(
            message,
            "У вас пока нет путешествий. Создайте первое путешествие!",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    trips_data = []
    for trip in trips:
        trips_data.append({
            'id': trip.id,
            'home_country': trip.home_country,
            'dest_country': trip.dest_country,
            'active': trip.active
        })
    
    keyboard = get_trips_keyboard(trips_data)
    bot.reply_to(
        message,
        "✈️ *Ваши путешествия:*\n\nВыберите путешествие для активации:",
        parse_mode='Markdown',
        reply_markup=keyboard
    )


def show_balance(message):
    """Show current balance"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.reply_to(
            message,
            "У вас нет активного путешествия. Сначала создайте путешествие командой /newtrip",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    # Проверяем на отрицательные значения
    if trip.dest_balance < 0 or trip.home_balance < 0:
        bot.reply_to(
            message,
            "⚠️ *Внимание! Отрицательный баланс обнаружен.*\n\n"
            f"Остаток: {format_amount(trip.dest_balance)} {trip.dest_currency} = {format_amount(trip.home_balance)} {trip.home_currency}\n\n"
            "Рекомендуется пополнить баланс.",
            parse_mode='Markdown',
            reply_markup=get_balance_keyboard()
        )
        return
    
    balance_text = f"""
💰 *Текущий баланс:*

*Остаток:* {format_amount(trip.dest_balance)} {trip.dest_currency} = {format_amount(trip.home_balance)} {trip.home_currency}

*Курс:* 1 {trip.home_currency} = {trip.rate} {trip.dest_currency}
*Путешествие:* {trip.home_country} → {trip.dest_country}
    """
    
    bot.reply_to(
        message,
        balance_text,
        parse_mode='Markdown',
        reply_markup=get_balance_keyboard()
    )


def start_top_up(message):
    """Start balance top-up process"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.reply_to(
            message,
            "У вас нет активного путешествия. Сначала создайте путешествие командой /newtrip",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    bot.reply_to(
        message,
        f"💰 *Пополнение баланса*\n\n"
        f"Выберите валюту для пополнения:\n"
        f"🏠 {trip.home_currency} ({trip.home_country})\n"
        f"✈️ {trip.dest_currency} ({trip.dest_country})",
        parse_mode='Markdown',
        reply_markup=get_top_up_currency_keyboard()
    )


def show_history(message):
    """Show expense history"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.reply_to(
            message,
            "У вас нет активного путешествия. Сначала создайте путешествие командой /newtrip",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    expenses = get_trip_expenses(trip.id)
    if not expenses:
        bot.reply_to(
            message,
            "История расходов пуста.",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    expenses_data = []
    for expense in expenses:
        expenses_data.append({
            'id': expense.id,
            'amount_dest': format_amount(expense.amount_dest),
            'amount_home': format_amount(expense.amount_home),
            'dest_currency': trip.dest_currency,
            'home_currency': trip.home_currency,
            'created_at': expense.created_at
        })
    
    keyboard = get_expense_history_keyboard(expenses_data)
    bot.reply_to(
        message,
        f"📊 *История расходов:*\n\nПутешествие: {trip.home_country} → {trip.dest_country}",
        parse_mode='Markdown',
        reply_markup=keyboard
    )


@bot.message_handler(func=lambda message: True)
@require_approval
def handle_text_message(message):
    """Handle text messages"""
    user_id = message.from_user.id
    text = message.text.strip()
    
    logger.info(f"handle_text_message: user {user_id}, text: '{text}'")
    
    # Handle conversation states FIRST
    if user_id in user_states:
        state = user_states[user_id]
        step = state.get('step')
        logger.info(f"User {user_id} state: {state}, step: {step}")
        
        if step == 'home_country':
            handle_home_country(message, text)
        elif step == 'dest_country':
            handle_dest_country(message, text)
        elif step == 'custom_rate':
            handle_custom_rate(message, text) 
        elif step == 'initial_amount':
            logger.info(f"Processing initial amount: {text}")
            handle_initial_amount(message, text)
        elif step == 'new_rate':
            handle_new_rate(message, text)
        elif step == 'rate_confirmation':
            logger.info(f"Processing rate confirmation: {text}")
            handle_rate_confirmation(message, text)
        elif step == 'top_up_home':
            logger.info(f"Processing top-up home currency: {text}")
            handle_top_up_home(message, text)
        elif step == 'top_up_dest':
            logger.info(f"Processing top-up dest currency: {text}")
            handle_top_up_dest(message, text)
        else:
            logger.warning(f"Unknown step: {step}")
            bot.reply_to(message, "Неизвестная команда. Используйте меню.")
        return  # Важно! Выходим из функции после обработки состояния
    
    # Check if it's a number (expense) ONLY if user is not in conversation state
    try:
        amount = float(text.replace(',', '.'))
        if amount > 0:
            logger.info(f"Detected expense input: {amount}")
            handle_expense_input(message, amount)
            return
    except ValueError:
        logger.info(f"Not a number, checking conversation states")
        pass
    
    # If no conversation state and not a number
    logger.info(f"User {user_id} not in user_states: {user_states}")
    bot.reply_to(message, "Используйте команды или меню для навигации.")


def handle_home_country(message, text):
    """Handle home country input"""
    user_id = message.from_user.id
    currency_code = get_currency_code(text)
    
    if not currency_code:
        bot.reply_to(
            message,
            "❌ Не удалось определить валюту. Попробуйте ввести название страны или код валюты (например: Россия, USD, Рубль)."
        )
        return
    
    user_states[user_id]['home_country'] = text
    user_states[user_id]['home_currency'] = currency_code
    user_states[user_id]['step'] = 'dest_country'
    
    bot.reply_to(
        message,
        f"✅ Страна отправления: {text} ({currency_code})\n\nВведите страну назначения:"
    )


def handle_dest_country(message, text):
    """Handle destination country input"""
    user_id = message.from_user.id
    currency_code = get_currency_code(text)
    
    if not currency_code:
        bot.reply_to(
            message,
            "❌ Не удалось определить валюту. Попробуйте ввести название страны или код валюты."
        )
        return
    
    user_states[user_id]['dest_country'] = text
    user_states[user_id]['dest_currency'] = currency_code
    
    # Get current exchange rate
    try:
        conversion_data = get_currency_conversion(
            user_states[user_id]['home_currency'],
            currency_code,
            1
        )
        
        if conversion_data and 'conversion_rate' in conversion_data:
            rate = conversion_data['conversion_rate']
            user_states[user_id]['rate'] = rate
            
            bot.reply_to(
                message,
                f"✅ Страна назначения: {text} ({currency_code})\n\n"
                f"💱 Текущий курс: 1 {user_states[user_id]['home_currency']} = {rate} {currency_code}\n\n"
                f"Подходит ли этот курс?",
                reply_markup=get_rate_confirmation_keyboard()
            )
        else:
            bot.reply_to(
                message,
                "❌ Ошибка при получении курса. Попробуйте позже."
            )
            del user_states[user_id]
    except Exception as e:
        logger.error(f"Error getting exchange rate: {e}")
        bot.reply_to(
            message,
            "❌ Ошибка при получении курса. Попробуйте позже."
        )
        del user_states[user_id]


def handle_custom_rate(message, text):
    """Handle custom rate input"""
    user_id = message.from_user.id
    
    try:
        rate = float(text.replace(',', '.'))
        if rate <= 0:
            bot.reply_to(message, "❌ Курс должен быть положительным числом.")
            return
        
        user_states[user_id]['rate'] = rate
        user_states[user_id]['step'] = 'initial_amount'
        
        bot.reply_to(
            message,
            f"✅ Курс установлен: 1 {user_states[user_id]['home_currency']} = {rate} {user_states[user_id]['dest_currency']}\n\n"
            f"Введите начальную сумму в {user_states[user_id]['home_currency']}:"
        )
    except ValueError:
        bot.reply_to(message, "❌ Введите корректное число для курса.")


def handle_initial_amount(message, text):
    """Handle initial amount input"""
    user_id = message.from_user.id
    logger.info(f"handle_initial_amount called for user {user_id} with text: {text}")
    
    try:
        amount = float(text.replace(',', '.'))
        logger.info(f"Parsed amount: {amount}")
        
        if amount <= 0:
            bot.reply_to(message, "❌ Сумма должна быть положительным числом.")
            return
        
        state = user_states[user_id]
        logger.info(f"User state: {state}")
        
        # Create trip
        user = get_user_by_telegram_id(user_id)
        logger.info(f"User found: {user}")
        
        if not user:
            bot.reply_to(message, "Ошибка: пользователь не найден.")
            del user_states[user_id]
            return
        
        trip = Trip(
            user_id=user.id,
            home_country=state['home_country'],
            dest_country=state['dest_country'],
            home_currency=state['home_currency'],
            dest_currency=state['dest_currency'],
            rate=state['rate'],
            home_balance=amount,
            dest_balance=amount * state['rate']
        )
        
        logger.info(f"Creating trip: {trip}")
        created_trip = create_trip(trip)
        logger.info(f"Created trip result: {created_trip}")
        
        if created_trip:
            bot.reply_to(
                message,
                f"🎉 *Путешествие создано!*\n\n"
                f"📍 {state['home_country']} → {state['dest_country']}\n"
                f"💰 Начальный баланс: {format_amount(amount)} {state['home_currency']} = {format_amount(created_trip.dest_balance)} {state['dest_currency']}\n"
                f"💱 Курс: 1 {state['home_currency']} = {state['rate']} {state['dest_currency']}\n\n"
                f"Теперь вы можете вводить суммы расходов в {state['dest_currency']}!",
                parse_mode='Markdown',
                reply_markup=get_main_menu_keyboard()
            )
        else:
            logger.error(f"Failed to create trip for user {user_id}")
            bot.reply_to(message, "❌ Ошибка при создании путешествия.")
        
        del user_states[user_id]
        
    except ValueError as e:
        logger.error(f"ValueError in handle_initial_amount: {e}")
        bot.reply_to(message, "❌ Введите корректное число для суммы.")
    except Exception as e:
        logger.error(f"Unexpected error in handle_initial_amount: {e}")
        bot.reply_to(message, "❌ Произошла неожиданная ошибка.")


def handle_rate_confirmation(message, text):
    """Handle rate confirmation input (fallback for text input)"""
    user_id = message.from_user.id
    logger.info(f"handle_rate_confirmation called for user {user_id} with text: {text}")
    
    # Если пользователь вводит текст вместо нажатия кнопки, переходим к ручному вводу
    user_states[user_id] = {'step': 'new_rate'}
    bot.reply_to(
        message,
        "Введите новый курс вручную:",
        reply_markup=get_cancel_keyboard()
    )


def handle_new_rate(message, text):
    """Handle new rate input"""
    user_id = message.from_user.id
    
    try:
        rate = float(text.replace(',', '.'))
        if rate <= 0:
            bot.reply_to(message, "❌ Курс должен быть положительным числом.")
            return
        
        user = get_user_by_telegram_id(user_id)
        if not user:
            bot.reply_to(message, "Ошибка: пользователь не найден.")
            del user_states[user_id]
            return
        
        trip = get_active_trip(user.id)
        if not trip:
            bot.reply_to(message, "Ошибка: активное путешествие не найдено.")
            del user_states[user_id]
            return
        
        if update_trip_rate(trip.id, rate):
            bot.reply_to(
                message,
                f"✅ Курс обновлен!\n\n"
                f"Новый курс: 1 {trip.home_currency} = {rate} {trip.dest_currency}\n"
                f"Баланс пересчитан автоматически.",
                reply_markup=get_main_menu_keyboard()
            )
        else:
            bot.reply_to(message, "❌ Ошибка при обновлении курса.")
        
        del user_states[user_id]
        
    except ValueError:
        bot.reply_to(message, "❌ Введите корректное число для курса.")


def handle_expense_input(message, amount):
    """Handle expense input"""
    user_id = message.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.reply_to(message, "Ошибка: пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.reply_to(
            message,
            "У вас нет активного путешествия. Сначала создайте путешествие командой /newtrip",
            reply_markup=get_main_menu_keyboard()
        )
        return
    
    # Convert to home currency using trip rate
    try:
        # Используем курс из путешествия для расчета
        # Если курс показывает 1 RUB = 0.01234 USD, то 1 USD = 1/0.01234 RUB
        amount_home = amount / trip.rate if trip.rate > 0 else 0
        
        bot.reply_to(
            message,
            f"💸 {format_amount(amount)} {trip.dest_currency} = {format_amount(amount_home)} {trip.home_currency}\n\n"
            f"Учесть как расход?",
            reply_markup=get_expense_confirmation_keyboard(amount, amount_home)
        )
    except Exception as e:
        logger.error(f"Error converting expense: {e}")
        bot.reply_to(
            message,
            "❌ Ошибка при конвертации суммы. Попробуйте позже."
        )


@bot.callback_query_handler(func=lambda call: call.data.startswith('rate_'))
def handle_rate_callback(call):
    """Handle rate confirmation callbacks"""
    user_id = call.from_user.id
    
    if call.data == 'rate_ok':
        # Это для создания путешествия - переходим к вводу суммы
        user_states[user_id]['step'] = 'initial_amount'
        bot.edit_message_text(
            f"✅ Курс принят!\n\nВведите начальную сумму в {user_states[user_id]['home_currency']}:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_cancel_keyboard()
        )
    elif call.data == 'rate_custom':
        # Это для создания путешествия - переходим к ручному вводу курса
        user_states[user_id]['step'] = 'custom_rate'
        bot.edit_message_text(
            f"Введите свой курс (1 {user_states[user_id]['home_currency']} = ? {user_states[user_id]['dest_currency']}):",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_cancel_keyboard()
        )
    elif call.data == 'rate_use_suggested':
        # Это для изменения курса - используем предложенный курс
        if user_id in user_states and 'suggested_rate' in user_states[user_id]:
            suggested_rate = user_states[user_id]['suggested_rate']
            trip_id = user_states[user_id]['trip_id']
            
            # Получаем информацию о путешествии для отображения валют
            user = get_user_by_telegram_id(user_id)
            if user:
                trip = get_active_trip(user.id)
                if trip:
                    if update_trip_rate(trip_id, suggested_rate):
                        bot.edit_message_text(
                            f"✅ Курс обновлен!\n\n"
                            f"Новый курс: 1 {trip.home_currency} = {suggested_rate} {trip.dest_currency}\n"
                            f"Баланс пересчитан автоматически.",
                            call.message.chat.id,
                            call.message.message_id,
                            reply_markup=get_main_menu_keyboard()
                        )
                    else:
                        bot.edit_message_text(
                            "❌ Ошибка при обновлении курса.",
                            call.message.chat.id,
                            call.message.message_id,
                            reply_markup=get_main_menu_keyboard()
                        )
                else:
                    bot.edit_message_text(
                        "❌ Активное путешествие не найдено.",
                        call.message.chat.id,
                        call.message.message_id,
                        reply_markup=get_main_menu_keyboard()
                    )
            else:
                bot.edit_message_text(
                    "❌ Пользователь не найден.",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=get_main_menu_keyboard()
                )
            
            del user_states[user_id]
        else:
            bot.answer_callback_query(call.id, "Ошибка: данные не найдены.")
    elif call.data == 'rate_manual':
        # Это для изменения курса - переходим к ручному вводу
        user_states[user_id]['step'] = 'new_rate'
        bot.edit_message_text(
            "Введите новый курс вручную:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_cancel_keyboard()
        )


@bot.callback_query_handler(func=lambda call: call.data.startswith('expense_'))
def handle_expense_callback(call):
    """Handle expense confirmation callbacks"""
    user_id = call.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.answer_callback_query(call.id, "Ошибка: пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.answer_callback_query(call.id, "Ошибка: активное путешествие не найдено.")
        return
    
    if call.data.startswith('expense_yes_'):
        # Parse amounts from callback data
        parts = call.data.split('_')
        amount_dest = float(parts[2])
        amount_home = float(parts[3])
        
        expense = add_expense(trip.id, amount_dest, amount_home)
        if expense:
            # Get updated trip data
            updated_trip = get_active_trip(user.id)
            if updated_trip:
                bot.edit_message_text(
                    f"✅ Расход учтен!\n\n"
                    f"💰 Остаток: {format_amount(updated_trip.dest_balance)} {trip.dest_currency} = {format_amount(updated_trip.home_balance)} {trip.home_currency}",
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=get_main_menu_keyboard()
                )
            else:
                bot.answer_callback_query(call.id, "Расход учтен!")
        else:
            bot.answer_callback_query(call.id, "Ошибка при сохранении расхода.")
    
    elif call.data == 'expense_no':
        bot.edit_message_text(
            "❌ Расход отменен.",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_menu_keyboard()
        )


@bot.callback_query_handler(func=lambda call: call.data.startswith('select_trip_'))
def handle_select_trip_callback(call):
    """Handle trip selection callback"""
    user_id = call.from_user.id
    trip_id = int(call.data.split('_')[2])
    
    user = get_user_by_telegram_id(user_id)
    if not user:
        bot.answer_callback_query(call.id, "Ошибка: пользователь не найден.")
        return
    
    if set_active_trip(user.id, trip_id):
        bot.edit_message_text(
            "✅ Путешествие активировано!",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_menu_keyboard()
        )
    else:
        bot.answer_callback_query(call.id, "Ошибка при активации путешествия.")


@bot.callback_query_handler(func=lambda call: call.data.startswith('delete_expense_'))
def handle_delete_expense_callback(call):
    """Handle expense deletion callback"""
    user_id = call.from_user.id
    expense_id = int(call.data.split('_')[2])
    
    user = get_user_by_telegram_id(user_id)
    if not user:
        bot.answer_callback_query(call.id, "Ошибка: пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.answer_callback_query(call.id, "Ошибка: активное путешествие не найдено.")
        return
    
    if delete_expense(expense_id):
        bot.edit_message_text(
            "✅ Расход удален!",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=get_main_menu_keyboard()
        )
    else:
        bot.answer_callback_query(call.id, "Ошибка при удалении расхода.")


@bot.callback_query_handler(func=lambda call: call.data.startswith('approve_user_'))
def handle_approve_user_callback(call):
    """Handle user approval callback"""
    if not is_admin(call.from_user.id, admin_ids_cache):
        bot.answer_callback_query(call.id, "У вас нет прав администратора.")
        return
    
    telegram_id = int(call.data.split('_')[2])
    
    if approve_user(telegram_id):
        bot.edit_message_text(
            f"✅ Пользователь {telegram_id} одобрен!",
            call.message.chat.id,
            call.message.message_id
        )
        
        # Notify user
        try:
            bot.send_message(
                telegram_id,
                "🎉 Ваш запрос одобрен! Теперь вы можете использовать бота.",
                reply_markup=get_main_menu_keyboard()
            )
        except Exception as e:
            logger.error(f"Error notifying approved user {telegram_id}: {e}")
    else:
        bot.answer_callback_query(call.id, "Ошибка при одобрении пользователя.")


def handle_top_up_home(message, text):
    """Handle top-up in home currency"""
    user_id = message.from_user.id
    logger.info(f"handle_top_up_home called for user {user_id} with text: {text}")
    
    try:
        amount = float(text.replace(',', '.'))
        if amount <= 0:
            bot.reply_to(message, "❌ Сумма должна быть положительным числом.")
            return
        
        user = get_user_by_telegram_id(user_id)
        if not user:
            bot.reply_to(message, "Ошибка: пользователь не найден.")
            del user_states[user_id]
            return
        
        trip = get_active_trip(user.id)
        if not trip:
            bot.reply_to(message, "Ошибка: активное путешествие не найдено.")
            del user_states[user_id]
            return
        
        # Пополняем баланс в валюте отправления
        new_home_balance = trip.home_balance + amount
        new_dest_balance = new_home_balance * trip.rate
        
        # Обновляем баланс в базе данных
        if update_trip_balance(trip.id, new_home_balance, new_dest_balance):
            bot.reply_to(
                message,
                f"✅ Баланс пополнен!\n\n"
                f"Добавлено: {format_amount(amount)} {trip.home_currency}\n"
                f"Новый баланс: {format_amount(new_dest_balance)} {trip.dest_currency} = {format_amount(new_home_balance)} {trip.home_currency}",
                reply_markup=get_main_menu_keyboard()
            )
        else:
            bot.reply_to(message, "❌ Ошибка при пополнении баланса.")
        
        del user_states[user_id]
        
    except ValueError:
        bot.reply_to(message, "❌ Введите корректное число для суммы.")


def handle_top_up_dest(message, text):
    """Handle top-up in destination currency"""
    user_id = message.from_user.id
    logger.info(f"handle_top_up_dest called for user {user_id} with text: {text}")
    
    try:
        amount = float(text.replace(',', '.'))
        if amount <= 0:
            bot.reply_to(message, "❌ Сумма должна быть положительным числом.")
            return
        
        user = get_user_by_telegram_id(user_id)
        if not user:
            bot.reply_to(message, "Ошибка: пользователь не найден.")
            del user_states[user_id]
            return
        
        trip = get_active_trip(user.id)
        if not trip:
            bot.reply_to(message, "Ошибка: активное путешествие не найдено.")
            del user_states[user_id]
            return
        
        # Пополняем баланс в валюте назначения
        new_dest_balance = trip.dest_balance + amount
        new_home_balance = new_dest_balance / trip.rate if trip.rate > 0 else 0
        
        # Обновляем баланс в базе данных
        if update_trip_balance(trip.id, new_home_balance, new_dest_balance):
            bot.reply_to(
                message,
                f"✅ Баланс пополнен!\n\n"
                f"Добавлено: {format_amount(amount)} {trip.dest_currency}\n"
                f"Новый баланс: {format_amount(new_dest_balance)} {trip.dest_currency} = {format_amount(new_home_balance)} {trip.home_currency}",
                reply_markup=get_main_menu_keyboard()
            )
        else:
            bot.reply_to(message, "❌ Ошибка при пополнении баланса.")
        
        del user_states[user_id]
        
    except ValueError:
        bot.reply_to(message, "❌ Введите корректное число для суммы.")


@bot.callback_query_handler(func=lambda call: call.data == 'top_up_balance')
@require_approval
def callback_top_up_balance(call):
    """Handle top up balance callback"""
    class FakeMessage:
        def __init__(self, original_message, user):
            self.from_user = user
            self.chat = original_message.chat
            self.message_id = original_message.message_id
    
    fake_message = FakeMessage(call.message, call.from_user)
    start_top_up(fake_message)


@bot.callback_query_handler(func=lambda call: call.data == 'top_up_home')
@require_approval
def callback_top_up_home(call):
    """Handle top up home currency callback"""
    user_id = call.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.answer_callback_query(call.id, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.answer_callback_query(call.id, "Активное путешествие не найдено.")
        return
    
    user_states[user_id] = {'step': 'top_up_home'}
    
    bot.edit_message_text(
        f"💰 *Пополнение в {trip.home_currency}*\n\n"
        f"Введите сумму для пополнения в {trip.home_currency}:",
        call.message.chat.id,
        call.message.message_id,
        parse_mode='Markdown',
        reply_markup=get_cancel_keyboard()
    )


@bot.callback_query_handler(func=lambda call: call.data == 'top_up_dest')
@require_approval
def callback_top_up_dest(call):
    """Handle top up destination currency callback"""
    user_id = call.from_user.id
    user = get_user_by_telegram_id(user_id)
    
    if not user:
        bot.answer_callback_query(call.id, "Пользователь не найден.")
        return
    
    trip = get_active_trip(user.id)
    if not trip:
        bot.answer_callback_query(call.id, "Активное путешествие не найдено.")
        return
    
    user_states[user_id] = {'step': 'top_up_dest'}
    
    bot.edit_message_text(
        f"💰 *Пополнение в {trip.dest_currency}*\n\n"
        f"Введите сумму для пополнения в {trip.dest_currency}:",
        call.message.chat.id,
        call.message.message_id,
        parse_mode='Markdown',
        reply_markup=get_cancel_keyboard()
    )


@bot.callback_query_handler(func=lambda call: call.data.startswith('deny_user_'))
def handle_deny_user_callback(call):
    """Handle user denial callback"""
    if not is_admin(call.from_user.id, admin_ids_cache):
        bot.answer_callback_query(call.id, "У вас нет прав администратора.")
        return
    
    telegram_id = int(call.data.split('_')[2])
    
    if deny_user(telegram_id):
        bot.edit_message_text(
            f"❌ Пользователь {telegram_id} отклонен!",
            call.message.chat.id,
            call.message.message_id
        )
        
        # Notify user
        try:
            bot.send_message(
                telegram_id,
                "❌ Ваш запрос отклонен администратором."
            )
        except Exception as e:
            logger.error(f"Error notifying denied user {telegram_id}: {e}")
    else:
        bot.answer_callback_query(call.id, "Ошибка при отклонении пользователя.")


@bot.callback_query_handler(func=lambda call: call.data == 'cancel')
def handle_cancel_callback(call):
    """Handle cancel callback"""
    user_id = call.from_user.id
    
    if user_id in user_states:
        del user_states[user_id]
    
    bot.edit_message_text(
        "❌ Операция отменена.",
        call.message.chat.id,
        call.message.message_id,
        reply_markup=get_main_menu_keyboard()
    )
