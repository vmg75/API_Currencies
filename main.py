"""
Main entry point for the Telegram Traveler Wallet Bot
"""
import logging
import sys
from pathlib import Path

# Add current directory to Python path for imports
sys.path.append(str(Path(__file__).parent))

from config import TELEGRAM_TOKEN
from db import init_db
from handlers import bot
from utils import init_admin_cache

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('./log/bot.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def main():
    """Main function to start the bot"""
    try:
        logger.info("Starting Telegram Traveler Wallet Bot...")
        
        # Initialize database
        logger.info("Initializing database...")
        init_db()
        logger.info("Database initialized successfully")
        
        # Initialize admin cache
        logger.info("Initializing admin cache...")
        init_admin_cache()
        logger.info("Admin cache initialized successfully")
        
        # Check if token is available
        if not TELEGRAM_TOKEN:
            logger.error("TELEGRAM_TOKEN not found in environment variables")
            sys.exit(1)
        
        logger.info("Bot token found, starting polling...")
        
        # Start bot polling
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Error starting bot: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
