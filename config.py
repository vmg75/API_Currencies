"""
Configuration settings for the Telegram bot
"""
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Telegram bot configuration
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")

if not TELEGRAM_TOKEN:
    raise ValueError("TELEGRAM_TOKEN not found in environment variables")

# Database configuration
DB_PATH = "traveler_wallet.db"

# Bot settings
BOT_NAME = "Traveler Wallet Bot"
BOT_DESCRIPTION = "Мини-кошелёк для путешественника с поддержкой множественных валют"

# Admin file
ADMIN_FILE = ".admins"
