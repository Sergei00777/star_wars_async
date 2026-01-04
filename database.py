import aiosqlite
from dataclasses import dataclass
from typing import Optional

@dataclass
class Character:
    id: int
    name: str
    birth_year: str
    eye_color: str
    gender: str
    hair_color: str
    homeworld: str  # URL домашнего мира
    mass: str
    skin_color: str

async def init_db():
    """Инициализация базы данных и создание таблицы"""
    async with aiosqlite.connect('starwars.db') as db:
        await db.execute('''
            CREATE TABLE IF NOT EXISTS characters (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                birth_year TEXT,
                eye_color TEXT,
                gender TEXT,
                hair_color TEXT,
                homeworld TEXT,
                mass TEXT,
                skin_color TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        await db.execute('''
            CREATE INDEX IF NOT EXISTS idx_name ON characters(name)
        ''')
        await db.commit()

async def save_character(db: aiosqlite.Connection, character: Character):
    """Сохранение персонажа в базу данных"""
    await db.execute('''
        INSERT OR REPLACE INTO characters 
        (id, name, birth_year, eye_color, gender, hair_color, homeworld, mass, skin_color)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        character.id, character.name, character.birth_year,
        character.eye_color, character.gender, character.hair_color,
        character.homeworld, character.mass, character.skin_color
    ))