import os
import logging
from dotenv import load_dotenv

# Загружаем переменные окружения
# override=True — чтобы значения из .env перекрывали уже установленные переменные окружения
load_dotenv(override=True)

# Настройка логирования
def setup_logging():
    """Настраивает логирование для приложения"""
    # Создаем папку для логов если её нет
    log_dir = 'logs'
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    
    # Настройка форматирования
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Настройка файлового хендлера
    file_handler = logging.FileHandler(
        os.path.join(log_dir, 'bot.log'),
        encoding='utf-8'
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    
    # Настройка консольного хендлера
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # Настройка корневого логгера
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

# Инициализируем логирование
logger = setup_logging()

# Конфигурация стилей по папкам
# Ключ - номер папки, значение - список подходящих стилей
folder_styles = {
    '1': ['свидание', 'офис', 'учеба', 'прогулка'],
    '2': ['прогулка', 'учеба'],
    '3': ['учеба', 'прогулка'],
    '4': ['свидание', 'офис', 'учеба', 'прогулка'],
    '5': ['свидание', 'офис', 'учеба', 'прогулка'],
    '6': ['свидание', 'офис', 'учеба', 'прогулка'],
    '7': ['свидание', 'офис', 'учеба', 'прогулка'],
    '8': ['учеба'],
    '9': ['учеба', 'прогулка'],
    '10': ['свидание'],
    '11': ['офис', 'учеба'],

}

# Старый словарь styles оставляем для обратной совместимости
# но теперь он будет генерироваться автоматически из folder_styles
styles = {}

# Конфигурация бота
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
PRODUCT_BASE_URL = os.getenv('PRODUCT_BASE_URL', 'https://example.com/item')

# Пути к файлам
IMAGES_DIR = 'src/images'
TEMP_DIR = 'temp'

 
