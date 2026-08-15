import sqlite3
import datetime
from typing import Optional, Dict, Any
from pathlib import Path

class Database:
    def __init__(self, db_path: str = "bot_database.db"):
        """Инициализация базы данных"""
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Создает таблицы в базе данных"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Создаем таблицу пользователей
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    first_name TEXT,
                    last_name TEXT,
                    username TEXT,
                    registration_date TEXT,
                    consent_given BOOLEAN DEFAULT FALSE,
                    consent_date TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Таблица учета генераций по месяцам
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS usage_limits (
                    user_id INTEGER NOT NULL,
                    period TEXT NOT NULL,                -- формат YYYY-MM
                    generation_count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (user_id, period)
                )
            ''')
            
            conn.commit()
            print("✅ База данных инициализирована")
    
    def add_user(self, user_data: Dict[str, Any]) -> bool:
        """Добавляет нового пользователя в базу данных"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT OR IGNORE INTO users 
                    (user_id, first_name, last_name, username, registration_date)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    user_data['user_id'],
                    user_data.get('first_name'),
                    user_data.get('last_name'),
                    user_data.get('username'),
                    datetime.datetime.now().isoformat()
                ))
                
                conn.commit()
                return True
        except Exception as e:
            print(f"❌ Ошибка при добавлении пользователя: {e}")
            return False
    
    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Получает информацию о пользователе"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT user_id, first_name, last_name, username, 
                           registration_date, consent_given, consent_date
                    FROM users WHERE user_id = ?
                ''', (user_id,))
                
                row = cursor.fetchone()
                if row:
                    return {
                        'user_id': row[0],
                        'first_name': row[1],
                        'last_name': row[2],
                        'username': row[3],
                        'registration_date': row[4],
                        'consent_given': bool(row[5]),
                        'consent_date': row[6]
                    }
                return None
        except Exception as e:
            print(f"❌ Ошибка при получении пользователя: {e}")
            return None
    
    def update_consent(self, user_id: int) -> bool:
        """Обновляет статус согласия пользователя"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE users 
                    SET consent_given = TRUE, consent_date = ?
                    WHERE user_id = ?
                ''', (datetime.datetime.now().isoformat(), user_id))
                
                conn.commit()
                return True
        except Exception as e:
            print(f"❌ Ошибка при обновлении согласия: {e}")
            return False
    
    def is_user_registered(self, user_id: int) -> bool:
        """Проверяет, зарегистрирован ли пользователь"""
        return self.get_user(user_id) is not None
    
    def has_consent(self, user_id: int) -> bool:
        """Проверяет, дал ли пользователь согласие"""
        user = self.get_user(user_id)
        return user and user.get('consent_given', False) 

    # ===== Лимиты генераций =====
    def _current_period(self) -> str:
        """Возвращает текущий период в формате YYYY-MM"""
        now = datetime.datetime.now()
        return f"{now.year:04d}-{now.month:02d}"

    def get_generation_count(self, user_id: int, period: str = None) -> int:
        """Возвращает число генераций пользователя за период (YYYY-MM)."""
        try:
            if period is None:
                period = self._current_period()
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    '''SELECT generation_count FROM usage_limits WHERE user_id = ? AND period = ?''',
                    (user_id, period)
                )
                row = cursor.fetchone()
                return int(row[0]) if row else 0
        except Exception as e:
            print(f"❌ Ошибка при получении счётчика генераций: {e}")
            return 0

    def is_limit_exceeded(self, user_id: int, monthly_limit: int = 3) -> bool:
        """Проверяет, превышен ли месячный лимит генераций."""
        count = self.get_generation_count(user_id)
        return count >= monthly_limit

    def increment_generation(self, user_id: int) -> bool:
        """Инкрементирует счётчик генераций за текущий месяц."""
        try:
            period = self._current_period()
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                # Обеспечиваем наличие строки
                cursor.execute(
                    '''INSERT OR IGNORE INTO usage_limits (user_id, period, generation_count) VALUES (?, ?, 0)''',
                    (user_id, period)
                )
                # Инкремент
                cursor.execute(
                    '''UPDATE usage_limits SET generation_count = generation_count + 1 WHERE user_id = ? AND period = ?''',
                    (user_id, period)
                )
                conn.commit()
                return True
        except Exception as e:
            print(f"❌ Ошибка при инкременте счётчика генераций: {e}")
            return False