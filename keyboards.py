"""
Inline keyboard layouts for the Telegram bot
"""
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from typing import List, Optional, Dict, Any


def get_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Get main menu keyboard"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("🆕 Создать новое путешествие", callback_data="new_trip")
    )
    keyboard.row(
        InlineKeyboardButton("✈️ Мои путешествия", callback_data="my_trips"),
        InlineKeyboardButton("💰 Баланс", callback_data="balance")
    )
    keyboard.row(
        InlineKeyboardButton("📊 История расходов", callback_data="history"),
        InlineKeyboardButton("💱 Изменить курс", callback_data="set_rate")
    )
    
    return keyboard


def get_rate_confirmation_keyboard() -> InlineKeyboardMarkup:
    """Get rate confirmation keyboard for trip creation"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("✅ Подходит", callback_data="rate_ok"),
        InlineKeyboardButton("❌ Ввести свой", callback_data="rate_custom")
    )
    
    return keyboard


def get_rate_change_confirmation_keyboard() -> InlineKeyboardMarkup:
    """Get rate change confirmation keyboard"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("✅ Использовать актуальный", callback_data="rate_use_suggested"),
        InlineKeyboardButton("✏️ Ввести вручную", callback_data="rate_manual")
    )
    
    return keyboard


def get_expense_confirmation_keyboard(amount_dest: float, amount_home: float) -> InlineKeyboardMarkup:
    """Get expense confirmation keyboard"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("✅ Да", callback_data=f"expense_yes_{amount_dest}_{amount_home}"),
        InlineKeyboardButton("❌ Нет", callback_data="expense_no")
    )
    
    return keyboard


def get_trips_keyboard(trips: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Get trips selection keyboard"""
    keyboard = InlineKeyboardMarkup()
    
    for trip in trips:
        trip_text = f"{trip['home_country']} → {trip['dest_country']}"
        if trip['active']:
            trip_text += " (активное)"
        
        keyboard.row(
            InlineKeyboardButton(trip_text, callback_data=f"select_trip_{trip['id']}")
        )
    
    keyboard.row(
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")
    )
    
    return keyboard


def get_expense_history_keyboard(expenses: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Get expense history keyboard with delete buttons"""
    keyboard = InlineKeyboardMarkup()
    
    for expense in expenses:
        expense_text = f"{expense['amount_dest']} {expense['dest_currency']} = {expense['amount_home']} {expense['home_currency']}"
        expense_text += f" ({expense['created_at'].strftime('%d.%m.%Y %H:%M')})"
        
        keyboard.row(
            InlineKeyboardButton(expense_text, callback_data=f"expense_info_{expense['id']}")
        )
        keyboard.row(
            InlineKeyboardButton("🗑 Удалить", callback_data=f"delete_expense_{expense['id']}")
        )
    
    keyboard.row(
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")
    )
    
    return keyboard


def get_admin_approval_keyboard(telegram_id: int, username: Optional[str] = None) -> InlineKeyboardMarkup:
    """Get admin approval keyboard for new users"""
    keyboard = InlineKeyboardMarkup()
    
    user_info = f"@{username}" if username else f"ID: {telegram_id}"
    
    keyboard.row(
        InlineKeyboardButton("✅ Разрешить", callback_data=f"approve_user_{telegram_id}"),
        InlineKeyboardButton("❌ Запретить", callback_data=f"deny_user_{telegram_id}")
    )
    
    return keyboard


def get_back_keyboard() -> InlineKeyboardMarkup:
    """Get simple back keyboard"""
    keyboard = InlineKeyboardMarkup()
    keyboard.row(
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")
    )
    
    return keyboard


def get_balance_keyboard() -> InlineKeyboardMarkup:
    """Get balance keyboard with top-up options"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("💰 Пополнить баланс", callback_data="top_up_balance")
    )
    keyboard.row(
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")
    )
    
    return keyboard


def get_top_up_currency_keyboard() -> InlineKeyboardMarkup:
    """Get currency selection keyboard for top-up"""
    keyboard = InlineKeyboardMarkup()
    
    keyboard.row(
        InlineKeyboardButton("🏠 В валюте отправления", callback_data="top_up_home"),
        InlineKeyboardButton("✈️ В валюте назначения", callback_data="top_up_dest")
    )
    keyboard.row(
        InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")
    )
    
    return keyboard


def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Get cancel keyboard"""
    keyboard = InlineKeyboardMarkup()
    keyboard.row(
        InlineKeyboardButton("❌ Отмена", callback_data="cancel")
    )
    
    return keyboard
