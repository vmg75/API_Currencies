import requests
import dotenv
import os
import json
import logging
from datetime import datetime, timedelta

dotenv.load_dotenv()

# Настройка логирования
logger = logging.getLogger(__name__)

EXCHANGE_RATE_API_KEY = os.getenv("EXCHANGE_RATE_API_KEY")
CACHE_FILE = "cache/currency.json"
CACHE_DURATION_MINUTES = 10

def load_cache():
    """Загружает данные из кеша"""
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                logger.debug("Загружаем данные из кеша")
                return json.load(f)
    except json.JSONDecodeError as e:
        logger.warning(f"Ошибка парсинга JSON в кеше: {e}")
    except IOError as e:
        logger.warning(f"Ошибка чтения файла кеша: {e}")
    return None

def save_cache(data):
    """Сохраняет данные в кеш"""
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.debug("Данные успешно сохранены в кеш")
    except IOError as e:
        logger.error(f"Ошибка при сохранении кеша: {e}")
        raise

def is_cache_valid(cache_data):
    """Проверяет актуальность кеша"""
    if not cache_data or 'timestamp' not in cache_data:
        return False
    
    timestamp = cache_data['timestamp']
    if datetime.fromisoformat(timestamp) < datetime.now() - timedelta(minutes=CACHE_DURATION_MINUTES):
        return False
    
    api_data = cache_data['data']
    if 'time_next_update_unix' not in api_data:
        return False
    
    # Проверяем время следующего обновления из API
    # Проверяем, что значение действительно в формате unix time (int или float)
    time_next_update_unix = api_data.get('time_next_update_unix')
    # Проверяем, что время следующего обновления больше текущего времени
    if time_next_update_unix < datetime.now().timestamp():
        return False
    return True

def get_api_data(url: str) -> dict:
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.Timeout:
        logger.error(f"Таймаут при запросе к API: {url}")
        return {}
    except requests.exceptions.ConnectionError:
        logger.error(f"Ошибка соединения при запросе к API: {url}")
        return {}
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP ошибка при запросе к API: {url}: {e}")
        return {}
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при выполнении запроса к API: {url}: {e}")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Ошибка парсинга JSON из ответа API: {e}")
        return {}

def get_currency_rates(currency_code):
    """
    Получает курс валют с кешированием и обработкой ошибок
    
    Args:
        currency_code (str): Код валюты (например, 'USD', 'EUR')
    
    Returns:
        dict: Данные о курсе валют или пустой словарь в случае ошибки
    """
    logger.info(f"Запрос курса валюты: {currency_code}")
    
    # Проверяем входные данные
    if not currency_code or not isinstance(currency_code, str):
        logger.error(f"Некорректный код валюты: {currency_code}")
        return {}
    
    currency_code = currency_code.upper().strip()
    
    # Проверяем наличие API ключа
    if not EXCHANGE_RATE_API_KEY:
        logger.error("API ключ не найден в переменных окружения")
        return {}
    
    logger.info(f"API ключ найден: {EXCHANGE_RATE_API_KEY[:10]}...")
    
    try:
        # Проверяем кеш
        cache_data = load_cache()
        
        if cache_data and is_cache_valid(cache_data):
            logger.info(f"Используем данные из кеша для валюты {currency_code}")
            return cache_data.get('data', {})
        
        # Если кеш неактуален или отсутствует, делаем запрос к API
        logger.info(f"Запрашиваем данные из API для валюты {currency_code}")
        url = f"https://v6.exchangerate-api.com/v6/{EXCHANGE_RATE_API_KEY}/latest/{currency_code}"
        api_data = get_api_data(url)
        # Проверяем структуру ответа
        if not isinstance(api_data, dict):
            logger.error(f"Некорректный формат ответа API для валюты {currency_code}")
            return {}
        
        # Проверяем наличие ошибок в ответе API
        if api_data.get('result') == 'error':
            error_message = api_data.get('error-type', 'Unknown error')
            logger.error(f"API вернул ошибку для валюты {currency_code}: {error_message}")
            return {}
        
        # Проверяем успешность запроса
        if api_data.get('result') != 'success':
            logger.warning(f"API вернул неожиданный результат для валюты {currency_code}: {api_data.get('result')}")
        
        # Сохраняем в кеш
        try:
            cache_data = {
                'timestamp': datetime.now().isoformat(),
                'data': api_data
            }
            save_cache(cache_data)
            logger.info(f"Данные для валюты {currency_code} сохранены в кеш")
        except Exception as e:
            logger.warning(f"Не удалось сохранить данные в кеш для валюты {currency_code}: {e}")
        
        logger.info(f"Успешно получены данные для валюты {currency_code}")
        return api_data
        
    except Exception as e:
        logger.error(f"Неожиданная ошибка при получении курса валюты {currency_code}: {e}")
        return {}

def get_currency_conversion(from_currency_code, to_currency_code, amount) -> float:
    """
    Получает курс конвертации валют
    
    Args:
        from_currency_code (str): Код валюты от которой конвертируем
        to_currency_code (str): Код валюты в которую конвертируем
        amount (float): Сумма для конвертации
    """
    logger.info(f"Запрос конвертации валюты: {from_currency_code} -> {to_currency_code} для суммы {amount}")
    
    # Проверяем входные данные
    if not from_currency_code or not isinstance(from_currency_code, str):
        logger.error(f"Некорректный код валюты от которой конвертируем: {from_currency_code}")
        return {}
    
    if not to_currency_code or not isinstance(to_currency_code, str):
        logger.error(f"Некорректный код валюты в которую конвертируем: {to_currency_code}")
        return {}
    
    if not amount or not isinstance(amount, (int, float)):
        logger.error(f"Некорректная сумма для конвертации: {amount}")
        return {}
    
    from_currency_code = from_currency_code.upper().strip()
    to_currency_code = to_currency_code.upper().strip()
    
    # Проверяем наличие API ключа
    if not EXCHANGE_RATE_API_KEY:
        logger.error("API ключ не найден в переменных окружения")
        return {}
    
    try:
        # Проверяем кеш
        cache_data = load_cache()
        
        if cache_data and is_cache_valid(cache_data):
            logger.info(f"Используем данные из кеша для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}")
            return cache_data.get('data', {})
        
        # Если кеш неактуален или отсутствует, делаем запрос к API
        logger.info(f"Запрашиваем данные из API для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}")
        url = f"https://v6.exchangerate-api.com/v6/{EXCHANGE_RATE_API_KEY}/pair/{from_currency_code}/{to_currency_code}/{amount}"
        api_data = get_api_data(url)
        # Проверяем структуру ответа
        if not isinstance(api_data, dict):
            logger.error(f"Некорректный формат ответа API для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}")
            return {}
        
        # Проверяем наличие ошибок в ответе API
        if api_data.get('result') == 'error':
            error_message = api_data.get('error-type', 'Unknown error')
            logger.error(f"API вернул ошибку для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}: {error_message}")
            return {}
        
        # Проверяем успешность запроса
        if api_data.get('result') != 'success':
            logger.warning(f"API вернул неожиданный результат для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}: {api_data.get('result')}")
        
        # Сохраняем в кеш
        try:
            cache_data = {
                'timestamp': datetime.now().isoformat(),
                'data': api_data
            }
            save_cache(cache_data)
            logger.info(f"Данные для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount} сохранены в кеш")
        except Exception as e:
            logger.warning(f"Не удалось сохранить данные в кеш для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}: {e}")
        
        logger.info(f"Успешно получены данные для конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}")
        return api_data

    except Exception as e:
        logger.error(f"Неожиданная ошибка при получении курса конвертации валюты {from_currency_code} -> {to_currency_code} для суммы {amount}: {e}")
        return {}

if __name__ == "__main__":
    currency_code = input("Enter the currency code: ")  # e.g. USD, EUR, GBP, etc.
    # print(get_currency_rates(currency_code))
    result = get_currency_conversion('USD', currency_code, 100)
    print(result.get('conversion_result', 0))
    print(result.get('conversion_rate', 0))
