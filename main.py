#!/usr/bin/env python3
"""
Главный файл для запуска Telegram-бота-стилиста
"""

import sys
import os
from pathlib import Path

# Добавляем текущую директорию в путь
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from src.bot import StylistBot
    from config import TELEGRAM_BOT_TOKEN, OPENAI_API_KEY, logger
except ImportError as e:
    print(f"❌ Ошибка импорта: {e}")
    print("Убедитесь, что все файлы созданы и зависимости установлены")
    sys.exit(1)

def check_requirements():
    """Проверяет все требования для запуска бота"""
    logger.info("🔍 Проверяю требования...")
    
    # Проверяем токены
    if not TELEGRAM_BOT_TOKEN:
        logger.error("❌ TELEGRAM_BOT_TOKEN не установлен в .env файле")
        return False
    
    if not OPENAI_API_KEY:
        logger.error("❌ OPENAI_API_KEY не установлен в .env файле")
        return False
    
    # Проверяем структуру папок
    images_dir = Path('src/images')
    if not images_dir.exists():
        logger.error("❌ Папка src/images не найдена")
        return False
    
    # Проверяем наличие папок с товарами
    article_folders = [f for f in images_dir.iterdir() if f.is_dir()]
    if not article_folders:
        logger.error("❌ Не найдены папки с товарами в src/images")
        return False
    
    logger.info(f"✅ Найдено {len(article_folders)} артикулов товаров")
    
    # Проверяем наличие изображений
    total_images = 0
    for folder in article_folders:
        images = [f for f in folder.iterdir() 
                  if f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp']]
        total_images += len(images)
    
    if total_images == 0:
        logger.error("❌ Не найдены изображения товаров")
        return False
    
    logger.info(f"✅ Найдено {total_images} изображений товаров")
    
    return True

def main():
    """Главная функция"""
    logger.info("🎨 Запуск Telegram-бота-стилиста")
    logger.info("=" * 50)
    
    # Проверяем требования
    if not check_requirements():
        logger.error("\n❌ Не все требования выполнены")
        logger.info("📝 Создайте .env файл с токенами и убедитесь в наличии товаров")
        return
    
    logger.info("\n✅ Все требования выполнены")
    
    try:
        # Создаем и запускаем бота
        logger.info("\n🚀 Запускаю бота...")
        bot = StylistBot()
        bot.run()
        
    except KeyboardInterrupt:
        logger.info("\n🛑 Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"\n❌ Критическая ошибка: {e}")

if __name__ == "__main__":
    main()
