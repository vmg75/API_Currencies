"""
Data models for the Telegram bot
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class User:
    """User model"""
    id: Optional[int] = None
    telegram_id: int = 0
    username: Optional[str] = None
    approved: bool = False
    created_at: Optional[datetime] = None


@dataclass
class Trip:
    """Trip model"""
    id: Optional[int] = None
    user_id: int = 0
    home_country: str = ""
    dest_country: str = ""
    home_currency: str = ""
    dest_currency: str = ""
    rate: float = 0.0
    home_balance: float = 0.0
    dest_balance: float = 0.0
    active: bool = False
    created_at: Optional[datetime] = None


@dataclass
class Expense:
    """Expense model"""
    id: Optional[int] = None
    trip_id: int = 0
    amount_dest: float = 0.0
    amount_home: float = 0.0
    created_at: Optional[datetime] = None
