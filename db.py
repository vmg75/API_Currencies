"""
Database operations for SQLite
"""
import sqlite3
import logging
from typing import List, Optional, Tuple
from datetime import datetime
from contextlib import contextmanager

from models import User, Trip, Expense
from config import DB_PATH
from keyboards import get_admin_approval_keyboard

logger = logging.getLogger(__name__)


@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Initialize database with required tables"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Create users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    username TEXT,
                    approved INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create trips table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    home_country TEXT NOT NULL,
                    dest_country TEXT NOT NULL,
                    home_currency TEXT NOT NULL,
                    dest_currency TEXT NOT NULL,
                    rate REAL NOT NULL,
                    home_balance REAL NOT NULL,
                    dest_balance REAL NOT NULL,
                    active INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """)
            
            # Create expenses table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trip_id INTEGER NOT NULL,
                    amount_dest REAL NOT NULL,
                    amount_home REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (trip_id) REFERENCES trips(id)
                )
            """)
            
            conn.commit()
            logger.info("Database initialized successfully")
            
    except sqlite3.Error as e:
        logger.error(f"Error initializing database: {e}")
        raise


def get_user_by_telegram_id(telegram_id: int) -> Optional[User]:
    """Get user by telegram ID"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, telegram_id, username, approved, created_at FROM users WHERE telegram_id = ?",
                (telegram_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return User(
                    id=row["id"],
                    telegram_id=row["telegram_id"],
                    username=row["username"],
                    approved=bool(row["approved"]),
                    created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else None
                )
            # Если пользователь не найден, то создаем его в состоянии not approved
            # Попробуем получить username из объектов Telegram, если возможно
            username = None
            try:
                # Получаем username через telebot api, если бот доступен
                from handlers import bot
                user_obj = bot.get_chat(telegram_id)
                username = user_obj.username if hasattr(user_obj, "username") and user_obj.username else None
            except Exception as e:
                logger.warning(f"Не удалось получить username для telegram_id {telegram_id}: {e}")
            
            create_user(telegram_id, username)
            
            # Уведомляем администраторов, если доступны
            try:
                from handlers import admin_ids_cache
                for admin_id in admin_ids_cache:
                    admin_message_username = username if username else "без username"
                    bot.send_message(
                        admin_id,
                        f"Новый пользователь @{admin_message_username} (ID: {telegram_id}) хочет использовать бота. Разрешить?",
                        reply_markup=get_admin_approval_keyboard(telegram_id, username)
                    )
            except Exception as e:
                logger.warning(f"Не удалось уведомить администраторов: {e}")
            
            return None
            
    except sqlite3.Error as e:
        logger.error(f"Error getting user by telegram_id: {e}")
        return None


def create_user(telegram_id: int, username: Optional[str] = None) -> Optional[User]:
    """Create new user"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (telegram_id, username) VALUES (?, ?)",
                (telegram_id, username)
            )
            conn.commit()
            
            user_id = cursor.lastrowid
            return User(
                id=user_id,
                telegram_id=telegram_id,
                username=username,
                approved=False,
                created_at=datetime.now()
            )
            
    except sqlite3.Error as e:
        logger.error(f"Error creating user: {e}")
        return None


def approve_user(telegram_id: int) -> bool:
    """Approve user access"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE users SET approved = 1 WHERE telegram_id = ?",
                (telegram_id,)
            )
            conn.commit()
            return cursor.rowcount > 0
            
    except sqlite3.Error as e:
        logger.error(f"Error approving user: {e}")
        return False


def deny_user(telegram_id: int) -> bool:
    """Deny user access (delete user)"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM users WHERE telegram_id = ?",
                (telegram_id,)
            )
            conn.commit()
            return cursor.rowcount > 0
            
    except sqlite3.Error as e:
        logger.error(f"Error denying user: {e}")
        return False


def get_active_trip(user_id: int) -> Optional[Trip]:
    """Get user's active trip"""
    try:
        logger.info(f"Looking for active trip for user_id: {user_id}")
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT id, user_id, home_country, dest_country, home_currency, 
                   dest_currency, rate, home_balance, dest_balance, active, created_at 
                   FROM trips WHERE user_id = ? AND active = 1""",
                (user_id,)
            )
            row = cursor.fetchone()
            
            if row:
                logger.info(f"Found active trip: {row['id']}")
                return Trip(
                    id=row["id"],
                    user_id=row["user_id"],
                    home_country=row["home_country"],
                    dest_country=row["dest_country"],
                    home_currency=row["home_currency"],
                    dest_currency=row["dest_currency"],
                    rate=row["rate"],
                    home_balance=row["home_balance"],
                    dest_balance=row["dest_balance"],
                    active=bool(row["active"]),
                    created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else None
                )
            logger.info(f"No active trip found for user_id: {user_id}")
            return None
            
    except sqlite3.Error as e:
        logger.error(f"Error getting active trip: {e}")
        return None


def get_user_trips(user_id: int) -> List[Trip]:
    """Get all user's trips"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT id, user_id, home_country, dest_country, home_currency, 
                   dest_currency, rate, home_balance, dest_balance, active, created_at 
                   FROM trips WHERE user_id = ? ORDER BY created_at DESC""",
                (user_id,)
            )
            rows = cursor.fetchall()
            
            trips = []
            for row in rows:
                trips.append(Trip(
                    id=row["id"],
                    user_id=row["user_id"],
                    home_country=row["home_country"],
                    dest_country=row["dest_country"],
                    home_currency=row["home_currency"],
                    dest_currency=row["dest_currency"],
                    rate=row["rate"],
                    home_balance=row["home_balance"],
                    dest_balance=row["dest_balance"],
                    active=bool(row["active"]),
                    created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else None
                ))
            return trips
            
    except sqlite3.Error as e:
        logger.error(f"Error getting user trips: {e}")
        return []


def create_trip(trip: Trip) -> Optional[Trip]:
    """Create new trip"""
    try:
        logger.info(f"Creating trip for user_id: {trip.user_id}, home: {trip.home_country}, dest: {trip.dest_country}")
        
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Deactivate all other trips for this user
            cursor.execute(
                "UPDATE trips SET active = 0 WHERE user_id = ?",
                (trip.user_id,)
            )
            
            # Create new trip
            cursor.execute(
                """INSERT INTO trips (user_id, home_country, dest_country, home_currency, 
                   dest_currency, rate, home_balance, dest_balance, active) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (trip.user_id, trip.home_country, trip.dest_country, trip.home_currency,
                 trip.dest_currency, trip.rate, trip.home_balance, trip.dest_balance)
            )
            
            conn.commit()
            trip_id = cursor.lastrowid
            logger.info(f"Trip created successfully with ID: {trip_id}")
            
            return Trip(
                id=trip_id,
                user_id=trip.user_id,
                home_country=trip.home_country,
                dest_country=trip.dest_country,
                home_currency=trip.home_currency,
                dest_currency=trip.dest_currency,
                rate=trip.rate,
                home_balance=trip.home_balance,
                dest_balance=trip.dest_balance,
                active=True,
                created_at=datetime.now()
            )
            
    except sqlite3.Error as e:
        logger.error(f"Error creating trip: {e}")
        return None


def update_trip_rate(trip_id: int, new_rate: float) -> bool:
    """Update trip exchange rate"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Get current trip data
            cursor.execute(
                "SELECT home_balance FROM trips WHERE id = ?",
                (trip_id,)
            )
            row = cursor.fetchone()
            if not row:
                return False
            
            home_balance = row["home_balance"]
            dest_balance = home_balance * new_rate if new_rate > 0 else 0.0
            
            # Update trip with new rate and recalculated balance
            cursor.execute(
                "UPDATE trips SET rate = ?, dest_balance = ? WHERE id = ?",
                (new_rate, dest_balance, trip_id)
            )
            
            conn.commit()
            return cursor.rowcount > 0
            
    except sqlite3.Error as e:
        logger.error(f"Error updating trip rate: {e}")
        return False


def update_trip_balance(trip_id: int, home_balance: float, dest_balance: float) -> bool:
    """Update trip balance"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Update trip balance
            cursor.execute(
                "UPDATE trips SET home_balance = ?, dest_balance = ? WHERE id = ?",
                (home_balance, dest_balance, trip_id)
            )
            
            conn.commit()
            logger.info(f"Updated trip {trip_id} balance: {home_balance} home, {dest_balance} dest")
            return True
            
    except sqlite3.Error as e:
        logger.error(f"Error updating trip balance: {e}")
        return False


def set_active_trip(user_id: int, trip_id: int) -> bool:
    """Set trip as active"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Deactivate all trips for this user
            cursor.execute(
                "UPDATE trips SET active = 0 WHERE user_id = ?",
                (user_id,)
            )
            
            # Activate selected trip
            cursor.execute(
                "UPDATE trips SET active = 1 WHERE id = ? AND user_id = ?",
                (trip_id, user_id)
            )
            
            conn.commit()
            return cursor.rowcount > 0
            
    except sqlite3.Error as e:
        logger.error(f"Error setting active trip: {e}")
        return False


def add_expense(trip_id: int, amount_dest: float, amount_home: float) -> Optional[Expense]:
    """Add new expense"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Add expense
            cursor.execute(
                "INSERT INTO expenses (trip_id, amount_dest, amount_home) VALUES (?, ?, ?)",
                (trip_id, amount_dest, amount_home)
            )
            
            # Update trip balances
            cursor.execute(
                "UPDATE trips SET dest_balance = dest_balance - ?, home_balance = home_balance - ? WHERE id = ?",
                (amount_dest, amount_home, trip_id)
            )
            
            conn.commit()
            expense_id = cursor.lastrowid
            
            return Expense(
                id=expense_id,
                trip_id=trip_id,
                amount_dest=amount_dest,
                amount_home=amount_home,
                created_at=datetime.now()
            )
            
    except sqlite3.Error as e:
        logger.error(f"Error adding expense: {e}")
        return None


def get_trip_expenses(trip_id: int) -> List[Expense]:
    """Get all expenses for a trip"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, trip_id, amount_dest, amount_home, created_at FROM expenses WHERE trip_id = ? ORDER BY created_at DESC",
                (trip_id,)
            )
            rows = cursor.fetchall()
            
            expenses = []
            for row in rows:
                expenses.append(Expense(
                    id=row["id"],
                    trip_id=row["trip_id"],
                    amount_dest=row["amount_dest"],
                    amount_home=row["amount_home"],
                    created_at=datetime.fromisoformat(row["created_at"]) if row["created_at"] else None
                ))
            return expenses
            
    except sqlite3.Error as e:
        logger.error(f"Error getting trip expenses: {e}")
        return []


def delete_expense(expense_id: int) -> bool:
    """Delete expense and recalculate balances"""
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Get expense data
            cursor.execute(
                "SELECT trip_id, amount_dest, amount_home FROM expenses WHERE id = ?",
                (expense_id,)
            )
            row = cursor.fetchone()
            if not row:
                return False
            
            trip_id = row["trip_id"]
            amount_dest = row["amount_dest"]
            amount_home = row["amount_home"]
            
            # Delete expense
            cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
            
            # Restore balances
            cursor.execute(
                "UPDATE trips SET dest_balance = dest_balance + ?, home_balance = home_balance + ? WHERE id = ?",
                (amount_dest, amount_home, trip_id)
            )
            
            conn.commit()
            return cursor.rowcount > 0
            
    except sqlite3.Error as e:
        logger.error(f"Error deleting expense: {e}")
        return False
