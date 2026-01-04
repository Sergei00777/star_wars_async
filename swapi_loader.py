#!/usr/bin/env python3
import aiohttp
import asyncio
import aiosqlite
import sys  # Добавьте эту строку!
from database import Character, save_character, init_db
from typing import List, Optional


class SWAPILoader:
    def __init__(self, base_url: str = "https://www.swapi.tech/api/people/"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def fetch_total_count(self) -> int:
        """Получение общего количества персонажей"""
        try:
            async with self.session.get(self.base_url) as response:
                if response.status == 200:
                    data = await response.json()
                    # В API есть поле total_records с общим количеством
                    return data.get('total_records', 0)
        except Exception as e:
            print(f"❌ Ошибка при получении количества персонажей: {e}")
        return 0

    async def fetch_character(self, character_id: int) -> Optional[Character]:
        """Загрузка данных одного персонажа по ID"""
        url = f"{self.base_url}{character_id}"
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()

                    if data.get('message') == 'ok':
                        props = data['result']['properties']

                        return Character(
                            id=character_id,
                            name=props.get('name', ''),
                            birth_year=props.get('birth_year', ''),
                            eye_color=props.get('eye_color', ''),
                            gender=props.get('gender', ''),
                            hair_color=props.get('hair_color', ''),
                            homeworld=props.get('homeworld', ''),
                            mass=props.get('mass', ''),
                            skin_color=props.get('skin_color', '')
                        )
                elif response.status == 404:
                    print(f"⚠️ Персонаж с ID {character_id} не найден")
                else:
                    print(f"⚠️ Ошибка {response.status} для ID {character_id}")

        except Exception as e:
            print(f"❌ Ошибка при загрузке персонажа {character_id}: {e}")
        return None

    async def fetch_all_characters(self, max_workers: int = 10) -> List[Character]:
        """Асинхронная загрузка всех персонажей"""
        total = await self.fetch_total_count()
        print(f"📊 Всего персонажей для загрузки: {total}")

        if total == 0:
            return []

        characters = []
        semaphore = asyncio.Semaphore(max_workers)

        async def fetch_with_semaphore(char_id):
            async with semaphore:
                return await self.fetch_character(char_id)

        tasks = [fetch_with_semaphore(i) for i in range(1, total + 1)]

        # Показываем прогресс загрузки
        for i, task in enumerate(asyncio.as_completed(tasks), 1):
            character = await task
            if character:
                characters.append(character)
                if i % 10 == 0 or i == total:
                    print(f"📥 Загружено {i}/{total} персонажей")

        return characters

    async def save_to_database(self, characters: List[Character]):
        """Сохранение всех персонажей в базу данных"""
        if not characters:
            print("❌ Нет данных для сохранения")
            return

        async with aiosqlite.connect('starwars.db') as db:
            for i, character in enumerate(characters, 1):
                await save_character(db, character)
                if i % 10 == 0 or i == len(characters):
                    print(f"💾 Сохранено {i}/{len(characters)} персонажей в БД")
            await db.commit()

        print(f"✅ Всего сохранено {len(characters)} персонажей")


async def main():
    """Основная функция загрузки данных"""
    print("🚀 Начало загрузки персонажей Star Wars из SWAPI...")

    # Инициализация базы данных
    await init_db()

    # Загрузка данных
    async with SWAPILoader() as loader:
        characters = await loader.fetch_all_characters()

        if characters:
            await loader.save_to_database(characters)

            # Вывод статистики
            print("\n📊 Статистика загрузки:")
            print(f"   • Всего загружено: {len(characters)} персонажей")
            if len(characters) > 0:
                print(f"   • Примеры: {characters[0].name}")
                if len(characters) > 1:
                    print(f"             {characters[1].name}")

            # Пример проверки данных в БД
            async with aiosqlite.connect('starwars.db') as db:
                async with db.execute("SELECT COUNT(*) FROM characters") as cursor:
                    count = await cursor.fetchone()
                    print(f"   • В базе данных: {count[0]} записей")
        else:
            print("❌ Не удалось загрузить персонажей")


if __name__ == "__main__":
    # Настройка asyncio для Windows
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(main())