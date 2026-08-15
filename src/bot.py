import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, Message, CallbackQuery
import asyncio
import threading
from typing import Dict, Optional
from pathlib import Path
import logging

from config import TELEGRAM_BOT_TOKEN, PRODUCT_BASE_URL, logger
from .utils import get_random_product, get_random_product_by_style, download_telegram_photo, cleanup_temp_files, resize_image
from .openai_client import OpenAIClient
from .database import Database

class StylistBot:
    def __init__(self):
        """Инициализация бота-стилиста"""
        if not TELEGRAM_BOT_TOKEN:
            raise ValueError("TELEGRAM_BOT_TOKEN не установлен")
        
        # Инициализация бота с дополнительными настройками
        try:
            self.bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN)
            # Тестируем подключение
            bot_info = self.bot.get_me()
            logger.info(f"Подключение к боту успешно: @{bot_info.username}")
        except Exception as e:
            logger.error(f"Ошибка при инициализации бота: {e}")
            # Попытка с альтернативными настройками
            import requests
            session = requests.Session()
            session.verify = False  # Отключаем проверку SSL для тестирования
            self.bot = telebot.TeleBot(TELEGRAM_BOT_TOKEN, session=session)
        
        self.openai_client = OpenAIClient()
        self.database = Database()
        
        # Хранилище пользовательских фото (user_id -> photo_path)
        self.user_photos: Dict[int, str] = {}
        
        # Хранилище состояний пользователей (user_id -> selected_case)
        self.user_states: Dict[int, str] = {}
        
        # Регистрируем обработчики
        self._register_handlers()
        
        # Устанавливаем команды меню
        self._set_bot_commands()
    
    def _register_handlers(self):
        """Регистрирует все обработчики команд и сообщений"""
        
        @self.bot.message_handler(commands=['start', 'help', 'menu'])
        def handle_start(message: Message):
            self._handle_start(message)
        
        @self.bot.message_handler(commands=['menu'])
        def handle_menu(message: Message):
            self._handle_menu(message)
        
        @self.bot.message_handler(content_types=['photo'])
        def handle_photo(message: Message):
            self._handle_photo(message)
        
        @self.bot.callback_query_handler(func=lambda call: True)
        def handle_callback(call: CallbackQuery):
            self._handle_callback(call)
    
    def _handle_start(self, message: Message):
        """Обработчик команды /start"""
        user_id = message.from_user.id
        
        # Проверяем, зарегистрирован ли пользователь
        if not self.database.is_user_registered(user_id):
            # Регистрируем нового пользователя
            user_data = {
                'user_id': user_id,
                'first_name': message.from_user.first_name,
                'last_name': message.from_user.last_name,
                'username': message.from_user.username
            }
            self.database.add_user(user_data)
            logger.info(f"Зарегистрирован новый пользователь: {user_id}")
        
        # Проверяем, дал ли пользователь согласие
        if not self.database.has_consent(user_id):
            # Показываем сообщение о согласии
            self._show_consent_message(message)
            return
        
        # Если согласие дано, показываем обычное меню
        self._show_main_menu(message)
    
    def _show_consent_message(self, message: Message):
        """Показывает сообщение о согласии на обработку фото"""
        welcome_text = """
🎨 *Привет! Я виртуальный стилист бренда Luna Belle 👗*

Могу помочь Вам создать стильный образ на основе вашего фото и товаров из нашего магазина.

📸 **Как это работает:**
1. Отправьте мне свою фотографию
2. Выберите случай, по которому планируете образ
3. Я выберу случайный товар из ассортимента, исходя из выбранного сеттинга
4. Создам для вас реалистичный образ
5. Покажу результат с ссылкой на товар

✨ **Особенности:**
• Сохраняю ваше лицо и телосложение
• Создаю реалистичные повседневные образы
• Предлагаю актуальные товары
        """
        
        # Отправляем приветственное сообщение
        self.bot.reply_to(message, welcome_text, parse_mode='Markdown')
        
        # Отправляем сообщение о согласии
        consent_text = "📸 Для продолжения, подтвердите согласие на хранение и обработку вашего фото. Нажимая «Согласен», вы разрешаете использовать изображение для генерации образа."
        
        # Создаем клавиатуру с кнопкой согласия
        keyboard = InlineKeyboardMarkup(row_width=1)
        keyboard.add(InlineKeyboardButton("Согласен", callback_data="give_consent"))
        
        # Отправляем сообщение с кнопкой
        self.bot.send_message(message.chat.id, consent_text, reply_markup=keyboard)
    
    def _show_main_menu(self, message: Message):
        """Показывает основное меню с кнопками выбора стиля"""
        choice_text = "Выбери стиль, который хочешь примерить на себя! 📸"
        keyboard = self._create_start_keyboard()
        
        # Отправляем сообщение с кнопками
        self.bot.send_message(message.chat.id, choice_text, reply_markup=keyboard)
    
    def _set_bot_commands(self):
        """Устанавливает команды бота в меню"""
        from telebot.types import BotCommand
        
        commands = [
            BotCommand("start", "Запустить бота и выбрать стиль"),
        ]
        
        try:
            self.bot.set_my_commands(commands)
            logger.info("Команды бота установлены в меню")
        except Exception as e:
            logger.error(f"Ошибка при установке команд: {e}")
    
    def _create_start_keyboard(self) -> InlineKeyboardMarkup:
        """Создает клавиатуру с кнопками для выбора случая"""
        keyboard = InlineKeyboardMarkup(row_width=1)
        
        # Добавляем 4 кнопки в один столбец
        keyboard.add(InlineKeyboardButton("Свидание 💕", callback_data="case_date"))
        keyboard.add(InlineKeyboardButton("Офис 💼", callback_data="case_office"))
        keyboard.add(InlineKeyboardButton("Учеба 📚", callback_data="case_study"))
        keyboard.add(InlineKeyboardButton("Прогулка 🚶‍♀️", callback_data="case_walk"))
        
        return keyboard
    
    def _show_photo_requirements(self, message: Message):
        """Показывает требования к фото с примерами"""
        requirements_text = "Для достижения наилучшего результата рекомендую Вам отправлять *фото в одном из форматов на выбор*, как на примере выше - это позволит мне более точно отсканировать Вас  🌸"
        
        # Отправляем альбом с примерами фото
        media_group = []
        
        # Добавляем первое фото
        with open('src/info/1.jpg', 'rb') as photo1:
            media_group.append(telebot.types.InputMediaPhoto(photo1.read(), caption=requirements_text, parse_mode='Markdown'))
        
        # Добавляем второе фото
        with open('src/info/2.jpg', 'rb') as photo2:
            media_group.append(telebot.types.InputMediaPhoto(photo2.read()))
        
        # Отправляем альбом
        self.bot.send_media_group(message.chat.id, media_group)
    
    def _show_photo_recommendations(self, message: Message):
        """Показывает рекомендации по фото с примерами"""
        recommendation_text = "Для достижения наилучшего результата рекомендую Вам отправлять *фото в одном из форматов на выбор*, как на примере выше - это позволит мне более точно отсканировать Вас  🌸"
        
        # Создаем клавиатуру с кнопками
        keyboard = InlineKeyboardMarkup(row_width=2)
        keyboard.add(
            InlineKeyboardButton("Хочу переснять", callback_data="retake_photo"),
            InlineKeyboardButton("Меня все устраивает", callback_data="continue_processing")
        )
        
        # Отправляем альбом с примерами фото
        media_group = []
        
        # Добавляем первое фото
        with open('src/info/1.jpg', 'rb') as photo1:
            media_group.append(telebot.types.InputMediaPhoto(photo1.read(), caption=recommendation_text, parse_mode='Markdown'))
        
        # Добавляем второе фото
        with open('src/info/2.jpg', 'rb') as photo2:
            media_group.append(telebot.types.InputMediaPhoto(photo2.read()))
        
        # Отправляем альбом
        self.bot.send_media_group(message.chat.id, media_group)
        
        # Отправляем кнопки отдельным сообщением
        self.bot.send_message(message.chat.id, "Выберите действие:", reply_markup=keyboard)
    
    def _handle_photo(self, message: Message):
        """Обработчик получения фотографии"""
        try:
            user_id = message.from_user.id
            
            # Проверяем, дал ли пользователь согласие
            if not self.database.has_consent(user_id):
                self.bot.reply_to(
                    message,
                    "❌ Сначала необходимо дать согласие на обработку фото. Используйте команду /start."
                )
                return
            
            # Проверяем месячный лимит генераций
            if self.database.is_limit_exceeded(user_id, monthly_limit=3):
                self.bot.reply_to(
                    message,
                    "🚫 Лимит генераций на этот месяц исчерпан (3/3).\n\n"
                    "Подпишитесь, чтобы получить больше генераций, или попробуйте в следующем месяце."
                )
                return
            
            # Проверяем, выбран ли стиль пользователем
            if user_id not in self.user_states:
                choice_text = "Выбери стиль, который хочешь примерить на себя! 📸"
                keyboard = self._create_start_keyboard()
                
                self.bot.reply_to(
                    message,
                    choice_text,
                    reply_markup=keyboard
                )
                return
            
            # Получаем фото с максимальным качеством
            photo = message.photo[-1]
            
            # Скачиваем фото
            photo_path = download_telegram_photo(photo.file_id, self.bot)
            
            # Оптимизируем размер
            photo_path = resize_image(photo_path)
            
            # Сохраняем путь к фото пользователя
            self.user_photos[user_id] = photo_path
            
            # Отправляем сообщение о начале обработки
            processing_msg = self.bot.send_message(
                message.chat.id,
                "🔄 Обрабатываю ваше фото и подбираю образ...\n\n⏳ Это может занять 1-2 минуты"
            )
            
            # Запускаем обработку в отдельном потоке
            threading.Thread(
                target=self._process_outfit,
                args=(message, processing_msg, photo_path),
                daemon=True
            ).start()
            
        except Exception as e:
            self.bot.reply_to(
                message, 
                f"❓ Возникло сообщение об ошибке? Попробуйте повторить генерацию через несколько минут - я обрабатываю большое количество обращений и порой, в часы пика, приходится подождать"
            )
    
    def _process_outfit(self, message: Message, processing_msg: Message, photo_path: str):
        """Обрабатывает создание образа"""
        try:
            user_id = message.from_user.id
            
            # Проверяем, есть ли сохраненный стиль пользователя
            selected_style = self.user_states.get(user_id)
            
            if selected_style:
                # Выбираем товар с учетом стиля
                article, product_image_path = get_random_product_by_style(selected_style)
                logger.info(f"Выбран стиль: {selected_style}")
            else:
                # Если стиль не выбран, используем обычный выбор
                article, product_image_path = get_random_product()
                logger.warning("Стиль не выбран, использую случайный товар")
            
            # Обновляем статус
            self.bot.edit_message_text(
                "🎨 Генерирую изображение образа...",
                chat_id=processing_msg.chat.id,
                message_id=processing_msg.message_id
            )
            
            # Генерируем изображение образа с учетом стиля
            generated_image_path = self.openai_client.generate_outfit_image(
                photo_path, product_image_path, selected_style
            )
            
            if not generated_image_path:
                raise Exception("Не удалось сгенерировать изображение")

            # Инкрементируем счётчик успешной генерации
            self.database.increment_generation(user_id)
            
            # Создаем клавиатуру с кнопками
            keyboard = self._create_outfit_keyboard(article)
            
            # Отправляем результат
            with open(generated_image_path, 'rb') as photo:
                self.bot.send_photo(
                    chat_id=message.chat.id,
                    photo=photo,
                    caption="✨ *Ваш новый образ готов!*\n\n"
                           f"🎯 Артикул: `{article}`\n"
                           "💡 Образ создан с помощью ИИ-стилиста",
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
            
            # Удаляем сообщение о обработке
            self.bot.delete_message(
                chat_id=processing_msg.chat.id,
                message_id=processing_msg.message_id
            )
            
        except Exception as e:
            self.bot.edit_message_text(
                f"❓ Возникло сообщение об ошибке? Попробуйте повторить генерацию через несколько минут - я обрабатываю большое количество обращений и порой, в часы пика, приходится подождать",
                chat_id=processing_msg.chat.id,
                message_id=processing_msg.message_id
            )
    
    def _create_outfit_keyboard(self, article: str) -> InlineKeyboardMarkup:
        """Создает клавиатуру с кнопками для образа"""
        keyboard = InlineKeyboardMarkup(row_width=2)
        
        # Кнопка "Перейти к товару"
        product_url = f"{PRODUCT_BASE_URL}/{article}/detail.aspx?targetUrl=SP"
        keyboard.add(
            InlineKeyboardButton(
                "🛒 Перейти к товару", 
                url=product_url
            )
        )
        
        # Кнопка "Показать другой образ"
        keyboard.add(
            InlineKeyboardButton(
                "🔁 Показать другой образ", 
                callback_data="new_outfit"
            )
        )
        
        # Кнопка "Загрузить новое фото"
        keyboard.add(
            InlineKeyboardButton(
                "📸 Загрузить новое фото", 
                callback_data="upload_new_photo"
            )
        )
        
        return keyboard
    
    def _handle_callback(self, call: CallbackQuery):
        """Обработчик нажатий на кнопки"""
        try:
            if call.data == "share_outfit":
                self._handle_share_outfit(call)
            elif call.data == "new_outfit":
                self._handle_new_outfit(call)
            elif call.data.startswith("case_"):
                self._handle_case_selection(call)
            elif call.data == "retake_photo":
                self._handle_retake_photo(call)
            elif call.data == "continue_processing":
                self._handle_continue_processing(call)
            elif call.data == "upload_new_photo":
                self._handle_upload_new_photo(call)
            elif call.data == "give_consent":
                self._handle_give_consent(call)
            
            # Отвечаем на callback
            self.bot.answer_callback_query(call.id)
            
        except Exception as e:
            self.bot.answer_callback_query(
                call.id, 
                f"❌ Ошибка: {str(e)}"
            )
    
    def _handle_case_selection(self, call: CallbackQuery):
        """Обработчик выбора случая"""
        case_messages = {
            "case_date": "💕 Отлично! Вы выбрали случай 'Свидание'. Теперь отправьте мне свою фотографию, и я создам для вас романтичный образ! 📸",
            "case_office": "💼 Отлично! Вы выбрали случай 'Офис'. Теперь отправьте мне свою фотографию, и я создам для вас деловой образ! 📸",
            "case_study": "📚 Отлично! Вы выбрали случай 'Учеба'. Теперь отправьте мне свою фотографию, и я создам для вас комфортный образ для учебы! 📸",
            "case_walk": "🚶‍♀️ Отлично! Вы выбрали случай 'Прогулка'. Теперь отправьте мне свою фотографию, и я создам для вас стильный образ для прогулки! 📸"
        }
        
        case = call.data
        user_id = call.from_user.id
        
        if case in case_messages:
            # Сохраняем выбранный случай в состоянии пользователя
            case_mapping = {
                "case_date": "свидание",
                "case_office": "офис", 
                "case_study": "учеба",
                "case_walk": "прогулка"
            }
            
            self.user_states[user_id] = case_mapping[case]
            
            # Отправляем сообщение о выборе стиля
            self.bot.send_message(
                call.message.chat.id,
                case_messages[case]
            )
            
            # Показываем требования к фото с примерами
            self._show_photo_requirements(call.message)
    
    def _handle_retake_photo(self, call: CallbackQuery):
        """Обработчик кнопки 'Хочу переснять'"""
        self.bot.send_message(
            call.message.chat.id,
            "Пожалуйста, снова отправьте мне свою фотографию, и я подберу для вас образ"
        )
    
    def _handle_continue_processing(self, call: CallbackQuery):
        """Обработчик кнопки 'Меня все устраивает'"""
        user_id = call.from_user.id
        
        if user_id not in self.user_photos:
            self.bot.send_message(
                call.message.chat.id,
                "❌ Не найдено ваше фото. Отправьте новое фото для создания образа."
            )
            return
        
        # Получаем сохраненное фото пользователя
        photo_path = self.user_photos[user_id]
        
        # Отправляем сообщение о начале обработки
        processing_msg = self.bot.send_message(
            call.message.chat.id,
            "🔄 Обрабатываю ваше фото и подбираю образ...\n\n⏳ Это может занять 1-2 минуты"
        )
        
        # Запускаем обработку в отдельном потоке
        threading.Thread(
            target=self._process_outfit,
            args=(call.message, processing_msg, photo_path),
            daemon=True
        ).start()
    
    def _handle_upload_new_photo(self, call: CallbackQuery):
        """Обработчик кнопки 'Загрузить новое фото'"""
        self.bot.send_message(
            call.message.chat.id,
            "Пожалуйста, снова отправьте мне свою фотографию, и я подберу для вас образ"
        )
    
    def _handle_give_consent(self, call: CallbackQuery):
        """Обработчик кнопки 'Согласен'"""
        user_id = call.from_user.id
        
        # Обновляем статус согласия в базе данных
        if self.database.update_consent(user_id):
            logger.info(f"Пользователь {user_id} дал согласие на обработку фото")
            
            # Показываем основное меню
            self._show_main_menu(call.message)
        else:
            self.bot.send_message(
                call.message.chat.id,
                "❌ Произошла ошибка при сохранении согласия. Попробуйте еще раз."
            )
    
    def _handle_share_outfit(self, call: CallbackQuery):
        """Обработчик кнопки 'Поделиться образом'"""
        share_text = """
📤 *Поделитесь своим образом!*

✨ Покажите друзьям, как ИИ-стилист создал для вас новый образ!

💡 **Как поделиться:**
• Скопируйте это сообщение
• Отправьте друзьям или в социальные сети
• Добавьте хештег #ИИСтилист

🎯 **Ваш образ создан с помощью:**
• Искусственного интеллекта
• Реалистичной стилизации
• Товаров из нашего магазина
        """
        
        self.bot.send_message(
            call.message.chat.id,
            share_text,
            parse_mode='Markdown'
        )
    
    def _handle_new_outfit(self, call: CallbackQuery):
        """Обработчик кнопки 'Показать другой образ'"""
        user_id = call.from_user.id
        
        # Проверяем, дал ли пользователь согласие
        if not self.database.has_consent(user_id):
            self.bot.send_message(
                call.message.chat.id,
                "❌ Сначала необходимо дать согласие на обработку фото. Используйте команду /start."
            )
            return
        
        # Проверяем, выбран ли стиль пользователем
        if user_id not in self.user_states:
            choice_text = "Выбери стиль, который хочешь примерить на себя! 📸"
            keyboard = self._create_start_keyboard()
            
            self.bot.send_message(
                call.message.chat.id,
                choice_text,
                reply_markup=keyboard
            )
            return
        
        if user_id not in self.user_photos:
            self.bot.send_message(
                call.message.chat.id,
                "❌ Не найдено ваше фото. Отправьте новое фото для создания образа."
            )
            return
        
        # Получаем сохраненное фото пользователя
        photo_path = self.user_photos[user_id]
        
        # Отправляем сообщение о начале обработки
        processing_msg = self.bot.send_message(
            call.message.chat.id,
            "🔄 Создаю новый образ...\n\n⏳ Это может занять 1-2 минуты"
        )
        
        # Запускаем обработку в отдельном потоке
        threading.Thread(
            target=self._process_outfit,
            args=(call.message, processing_msg, photo_path),
            daemon=True
        ).start()
    
    def run(self):
        """Запускает бота"""
        logger.info("Бот-стилист запущен!")
        logger.info("📸 Ожидаю фотографии пользователей...")
        
        try:
            # Настройки для обхода SSL проблем
            import urllib3
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
            
            # Попытка подключения с повторными попытками
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    logger.info(f"🔄 Попытка подключения {attempt + 1}/{max_retries}...")
                    self.bot.polling(none_stop=True, interval=1, timeout=60)
                    break
                except Exception as e:
                    if "SSL" in str(e) or "DECRYPTION_FAILED" in str(e):
                        logger.warning(f"⚠️ SSL ошибка (попытка {attempt + 1}): {e}")
                        if attempt < max_retries - 1:
                            logger.info("⏳ Повторная попытка через 5 секунд...")
                            import time
                            time.sleep(5)
                        else:
                            logger.error("❌ Не удалось установить SSL соединение")
                            raise e
                    else:
                        raise e
                        
        except KeyboardInterrupt:
            logger.info("\n🛑 Бот остановлен пользователем")
            cleanup_temp_files()
        except Exception as e:
            logger.error(f"❌ Критическая ошибка при запуске бота: {e}")
            logger.info("💡 Возможные решения:")
            logger.info("   • Проверьте интернет-соединение")
            logger.info("   • Убедитесь, что токен бота правильный")
            logger.info("   • Попробуйте использовать VPN")
            cleanup_temp_files() 