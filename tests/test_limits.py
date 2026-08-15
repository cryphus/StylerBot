import os
import sqlite3
import datetime

import pytest

from src.database import Database


def make_temp_db(tmp_path):
    db_file = tmp_path / "test_bot_database.db"
    return Database(db_path=str(db_file))


def test_initial_count_is_zero(tmp_path):
    db = make_temp_db(tmp_path)
    user_id = 123
    assert db.get_generation_count(user_id) == 0
    assert db.is_limit_exceeded(user_id, monthly_limit=3) is False


def test_increment_and_limit_check(tmp_path):
    db = make_temp_db(tmp_path)
    user_id = 456

    for i in range(3):
        assert db.is_limit_exceeded(user_id, monthly_limit=3) is False
        assert db.increment_generation(user_id) is True

    # После 3 инкрементов при лимите 3 — превышение
    assert db.is_limit_exceeded(user_id, monthly_limit=3) is True
    assert db.get_generation_count(user_id) == 3


def test_new_month_resets_counter(tmp_path, monkeypatch):
    db = make_temp_db(tmp_path)
    user_id = 789

    # Набиваем 3 генерации в текущем месяце
    for _ in range(3):
        db.increment_generation(user_id)
    assert db.is_limit_exceeded(user_id, monthly_limit=3) is True

    # Подменяем _current_period на следующий месяц
    def _next_month():
        now = datetime.datetime.now()
        year = now.year + (1 if now.month == 12 else 0)
        month = 1 if now.month == 12 else now.month + 1
        return f"{year:04d}-{month:02d}"

    monkeypatch.setattr(db, "_current_period", _next_month)

    # В новом месяце счётчик начинаeтся с 0
    assert db.get_generation_count(user_id) == 0
    assert db.is_limit_exceeded(user_id, monthly_limit=3) is False
    db.increment_generation(user_id)
    assert db.get_generation_count(user_id) == 1


