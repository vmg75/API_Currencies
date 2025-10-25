"""
Utility functions for currency mapping and formatting
"""
from typing import Dict, List, Optional
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import logging
from config import ADMIN_FILE

logger = logging.getLogger(__name__)

# Currency mapping for Cyrillic countries and currencies
CURRENCY_ALIASES: Dict[str, str] = {
    # Countries (Cyrillic)
    'россия': 'RUB',
    'российская федерация': 'RUB',
    'беларусь': 'BYN',
    'казахстан': 'KZT',
    'украина': 'UAH',
    'грузия': 'GEL',
    'армения': 'AMD',
    'азербайджан': 'AZN',
    'турция': 'TRY',
    'китай': 'CNY',
    'япония': 'JPY',
    'великобритания': 'GBP',
    'англия': 'GBP',
    'франция': 'EUR',
    'германия': 'EUR',
    'италия': 'EUR',
    'испания': 'EUR',
    'португалия': 'EUR',
    'нидерланды': 'EUR',
    'бельгия': 'EUR',
    'австрия': 'EUR',
    'польша': 'PLN',
    'чехия': 'CZK',
    'швейцария': 'CHF',
    'швеция': 'SEK',
    'норвегия': 'NOK',
    'финляндия': 'EUR',
    'эстония': 'EUR',
    'латвия': 'EUR',
    'литва': 'EUR',
    'оаэ': 'AED',
    'эмираты': 'AED',
    'саудовская аравия': 'SAR',
    'египет': 'EGP',
    'израиль': 'ILS',
    'индия': 'INR',
    'сша': 'USD',
    'соединенные штаты': 'USD',
    'америка': 'USD',
    'канада': 'CAD',
    'мексика': 'MXN',
    'бразилия': 'BRL',
    'аргентина': 'ARS',
    'чили': 'CLP',
    'перу': 'PEN',
    'австралия': 'AUD',
    'новая зеландия': 'NZD',
    'сингапур': 'SGD',
    'южная корея': 'KRW',
    'таиланд': 'THB',
    'вьетнам': 'VND',
    'индонезия': 'IDR',
    'малайзия': 'MYR',
    'филиппины': 'PHP',
    'юар': 'ZAR',
    'южная африка': 'ZAR',
    'марокко': 'MAD',
    'тунис': 'TND',
    
    # Currency names (Cyrillic)
    'рубль': 'RUB',
    'рубли': 'RUB',
    'тенге': 'KZT',
    'драм': 'AMD',
    'манат': 'AZN',
    'лари': 'GEL',
    'юань': 'CNY',
    'юани': 'CNY',
    'йена': 'JPY',
    'ена': 'JPY',
    'доллар': 'USD',
    'доллары': 'USD',
    'евро': 'EUR',
    'фунт': 'GBP',
    'фунты': 'GBP',
    'лира': 'TRY',
    'лиры': 'TRY',
    'реал': 'BRL',
    'песо': 'MXN',
    'рупия': 'INR',
    'франк': 'CHF',
    'крона': 'SEK',
    'кроны': 'CZK',
    'вона': 'KRW',
    'бат': 'THB',
    'донг': 'VND',
    'дирхам': 'AED',
    'риал': 'SAR',
    'шекель': 'ILS',
    'шекели': 'ILS',
    'лев': 'BGN',
}


def _normalize(text: str) -> str:
    """Normalize text for comparison"""
    return text.strip().lower()


def get_currency_code(raw_value: str) -> Optional[str]:
    """
    Resolve ISO currency code from user input
    
    Args:
        raw_value: Country or currency name in Cyrillic, or ISO code
        
    Returns:
        ISO currency code or None if input cannot be resolved
    """
    if not raw_value:
        return None
    
    value = _normalize(raw_value)
    
    # Check if it's already a valid currency code (3 letters)
    if len(value) == 3 and value.isalpha():
        return value.upper()
    
    # Check direct mapping
    return CURRENCY_ALIASES.get(value)


def format_amount(amount: float) -> str:
    """
    Format amount with space as thousand separator
    
    Args:
        amount: Amount to format
        
    Returns:
        Formatted amount string
    """
    if amount is None:
        return "0"
    
    # Convert to Decimal for precise formatting
    quantized = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    
    # Format with commas first, then replace with spaces
    formatted = f"{quantized:,.2f}"
    return formatted.replace(",", " ")

def init_admin_cache() -> bool:
    """Initialize admin cache and return True if successful"""
    global admin_ids_cache
    admin_ids_cache = load_admin_ids()
    return len(admin_ids_cache) > 0

def load_admin_ids(users_file: str = ADMIN_FILE) -> List[int]:
    """
    Load admin telegram IDs from file
    
    Returns:
        List of admin telegram IDs
    """
    admin_ids = []
    path = Path(users_file)
    
    if not path.exists():
        logger.warning(".admins file not found. Allowing all users by default.")
        return []
    
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            cleaned = line.strip()
            if cleaned and cleaned.isdigit():
                admin_ids.append(int(cleaned))
    except Exception as e:
        logger.error(f"Error reading .admins file: {e}")
    
    return admin_ids


def is_admin(telegram_id: int, admin_ids: Optional[List[int]] = None) -> bool:
    """
    Check if user is admin
    
    Args:
        telegram_id: Telegram user ID
        admin_ids: Optional list of admin IDs (if None, loads from file)
        
    Returns:
        True if user is admin
    """
    if admin_ids is None:
        admin_ids = load_admin_ids()
    return telegram_id in admin_ids
