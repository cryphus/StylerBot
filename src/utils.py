import os
import random
import shutil
from pathlib import Path
from typing import Tuple, Optional
import requests
from PIL import Image
import io
import logging

from config import logger

def get_random_product() -> Tuple[str, str]:
    """
    Выбирает случайный артикул и изображение из базы товаров
    
    Returns:
        Tuple[str, str]: (артикул, путь к изображению)
    """
    images_dir = Path('src/images')
    
    # Получаем список всех папок
    folders = [f for f in images_dir.iterdir() if f.is_dir()]
    
    if not folders:
        raise ValueError("Не найдены папки с товарами")
    
    # Выбираем случайную папку
    selected_folder = random.choice(folders)
    
    logger.debug(f"Выбрана папка: {selected_folder.name}")
    logger.debug(f"Полный путь: {selected_folder}")
    
    # Получаем список изображений в папке
    image_files = [f for f in selected_folder.iterdir() 
                   if f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp']]
    
    if not image_files:
        raise ValueError(f"Не найдены изображения в папке {selected_folder.name}")
    
    logger.debug(f"Найдено изображений в папке: {len(image_files)}")
    for i, img in enumerate(image_files):
        logger.debug(f"   {i+1}. {img.name}")
    
    # Выбираем случайное изображение
    selected_image = random.choice(image_files)
    
    # Извлекаем артикул из названия файла (убираем расширение)
    article = selected_image.stem  # Получаем имя файла без расширения
    
    logger.info(f"Выбрано изображение: {selected_image.name}")
    logger.info(f"Извлеченный артикул: {article}")
    
    return article, str(selected_image)

def get_random_product_by_style(style: str) -> Tuple[str, str]:
    """
    Выбирает случайный артикул и изображение из базы товаров с учетом стиля
    
    Args:
        style: Стиль одежды ('свидание', 'офис', 'учеба', 'прогулка')
        
    Returns:
        Tuple[str, str]: (артикул, путь к изображению)
    """
    from config import folder_styles
    
    images_dir = Path('src/images')
    
    # Получаем список всех папок
    folders = [f for f in images_dir.iterdir() if f.is_dir()]
    
    if not folders:
        raise ValueError("Не найдены папки с товарами")
    
    # Фильтруем папки по стилю
    available_folders = []
    for folder in folders:
        folder_name = folder.name
        if folder_name in folder_styles and style in folder_styles[folder_name]:
            available_folders.append(folder)
    
    if not available_folders:
        logger.warning(f"Не найдены папки для стиля '{style}', выбираю случайный товар")
        return get_random_product()
    
    # Выбираем случайную папку из подходящих
    selected_folder = random.choice(available_folders)
    
    logger.info(f"Выбрана папка для стиля '{style}': {selected_folder.name}")
    logger.debug(f"Полный путь: {selected_folder}")
    
    # Получаем список изображений в папке
    image_files = [f for f in selected_folder.iterdir() 
                   if f.suffix.lower() in ['.jpg', '.jpeg', '.png', '.webp']]
    
    if not image_files:
        raise ValueError(f"Не найдены изображения в папке {selected_folder.name}")
    
    logger.debug(f"Найдено изображений в папке: {len(image_files)}")
    for i, img in enumerate(image_files):
        logger.debug(f"   {i+1}. {img.name}")
    
    # Выбираем случайное изображение
    selected_image = random.choice(image_files)
    
    # Извлекаем артикул из названия файла (убираем расширение)
    article = selected_image.stem  # Получаем имя файла без расширения
    
    logger.info(f"Выбрано изображение: {selected_image.name}")
    logger.info(f"Извлеченный артикул: {article}")
    
    return article, str(selected_image)

def download_telegram_photo(file_id: str, bot) -> str:
    """
    Скачивает фото из Telegram и сохраняет во временную папку
    
    Args:
        file_id: ID файла в Telegram
        bot: Экземпляр бота
        
    Returns:
        str: Путь к сохраненному файлу
    """
    # Создаем временную папку если её нет
    temp_dir = Path('temp')
    temp_dir.mkdir(exist_ok=True)
    
    # Получаем информацию о файле
    file_info = bot.get_file(file_id)
    file_path = file_info.file_path
    
    # Скачиваем файл
    downloaded_file = bot.download_file(file_path)
    
    # Сохраняем во временную папку
    temp_file_path = temp_dir / f"user_photo_{file_id}.jpg"
    with open(temp_file_path, 'wb') as f:
        f.write(downloaded_file)
    
    return str(temp_file_path)

def cleanup_temp_files():
    """Очищает временные файлы"""
    temp_dir = Path('temp')
    if temp_dir.exists():
        shutil.rmtree(temp_dir)

def resize_image(image_path: str, max_size: Tuple[int, int] = (800, 800)) -> str:
    """
    Изменяет размер изображения для оптимизации
    
    Args:
        image_path: Путь к изображению
        max_size: Максимальные размеры (ширина, высота)
        
    Returns:
        str: Путь к измененному изображению
    """
    with Image.open(image_path) as img:
        # Конвертируем в RGB если нужно
        if img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Изменяем размер сохраняя пропорции
        img.thumbnail(max_size, Image.Resampling.LANCZOS)
        
        # Сохраняем обратно
        img.save(image_path, 'JPEG', quality=85)
    
    return image_path 