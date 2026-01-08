import aiohttp
import asyncio
import aiosqlite
import sys
import random
from database import Character, save_character, init_db
from typing import List, Optional, Dict, Any
from datetime import datetime


class SWAPILoader:
    def __init__(self, base_url: str = "https://www.swapi.tech/api"):
        self.base_url = base_url
        self.session: Optional[aiohttp.ClientSession] = None
        self.cache: Dict[str, str] = {}  # Кэш для названий по URL

    async def __aenter__(self):
        timeout = aiohttp.ClientTimeout(total=60, connect=15)
        connector = aiohttp.TCPConnector(limit_per_host=3, limit=5)
        self.session = aiohttp.ClientSession(timeout=timeout, connector=connector)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def fetch_by_url(self, url: str, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """Универсальный метод загрузки данных по URL"""
        for attempt in range(retry_count):
            try:
                if attempt > 0:
                    await asyncio.sleep(random.uniform(1.0, 2.0))

                async with self.session.get(url) as response:
                    if response.status == 200:
                        return await response.json()
                    elif response.status == 404:
                        return None
                    elif response.status == 429:  # Too Many Requests
                        await asyncio.sleep(random.uniform(2.0, 5.0))
                        continue
                    elif response.status >= 500:
                        if attempt < retry_count - 1:
                            await asyncio.sleep(random.uniform(1.0, 3.0))
                            continue
            except Exception as e:
                if attempt < retry_count - 1:
                    await asyncio.sleep(random.uniform(1.0, 2.0))
                    continue
                print(f"❌ Ошибка при загрузке {url}: {e}")
        return None

    async def fetch_name_from_url(self, url: str) -> str:
        """Получение названия сущности по URL"""
        if url in self.cache:
            return self.cache[url]

        data = await self.fetch_by_url(url)
        if data and data.get('message') == 'ok':
            name = data['result']['properties'].get('name', 'Unknown')
            self.cache[url] = name
            return name
        return 'Unknown'

    async def fetch_names_from_urls(self, urls: List[str]) -> str:
        """Получение списка названий из списка URL"""
        if not urls:
            return ''

        tasks = [self.fetch_name_from_url(url) for url in urls]
        names = await asyncio.gather(*tasks)
        return ", ".join(filter(None, names))

    async def fetch_all_character_urls(self) -> List[str]:
        """Получение всех URL персонажей через пагинацию"""
        character_urls = []
        page = 1
        limit = 10

        print("🔍 Получение списка всех персонажей через пагинацию...")

        while True:
            url = f"{self.base_url}/people?page={page}&limit={limit}"
            data = await self.fetch_by_url(url)

            if not data or data.get('message') != 'ok':
                break

            results = data.get('results', [])
            if not results:
                break

            for item in results:
                if 'url' in item:
                    character_urls.append(item['url'])

            print(f"📄 Страница {page}: найдено {len(results)} персонажей")

            # Проверяем, есть ли следующая страница
            if len(results) < limit:
                break

            page += 1
            await asyncio.sleep(0.5)  # Пауза между страницами

        print(f"📊 Всего найдено персонажей: {len(character_urls)}")
        return character_urls

    async def fetch_character_from_url(self, url: str) -> Optional[Character]:
        """Загрузка данных персонажа по URL"""
        try:
            data = await self.fetch_by_url(url)
            if not data or data.get('message') != 'ok':
                return None

            props = data['result']['properties']
            char_id = int(data['result'].get('uid', 0))

            # Получаем название родной планеты
            homeworld_name = 'Unknown'
            if props.get('homeworld'):
                homeworld_name = await self.fetch_name_from_url(props['homeworld'])

            # Получаем названия связанных сущностей
            films = await self.fetch_names_from_urls(props.get('films', []))
            species = await self.fetch_names_from_urls(props.get('species', []))
            starships = await self.fetch_names_from_urls(props.get('starships', []))
            vehicles = await self.fetch_names_from_urls(props.get('vehicles', []))

            return Character(
                id=char_id,
                name=props.get('name', ''),
                birth_year=props.get('birth_year', ''),
                eye_color=props.get('eye_color', ''),
                gender=props.get('gender', ''),
                hair_color=props.get('hair_color', ''),
                homeworld=homeworld_name,
                mass=props.get('mass', ''),
                skin_color=props.get('skin_color', ''),
                films=films,
                species=species,
                starships=starships,
                vehicles=vehicles
            )

        except Exception as e:
            print(f"❌ Ошибка при обработке персонажа {url}: {e}")
            return None

    async def fetch_all_characters(self, max_workers: int = 3) -> List[Character]:
        """Асинхронная загрузка всех персонажей"""
        character_urls = await self.fetch_all_character_urls()

        if not character_urls:
            return []

        characters = []
        semaphore = asyncio.Semaphore(max_workers)

        async def fetch_with_semaphore(url):
            async with semaphore:
                await asyncio.sleep(random.uniform(0.2, 0.8))  # Задержка между запросами
                return await self.fetch_character_from_url(url)

        # Создаем задачи для всех URL
        tasks = [fetch_with_semaphore(url) for url in character_urls]

        # Обрабатываем с прогресс-баром
        completed = 0
        total = len(tasks)

        for task in asyncio.as_completed(tasks):
            character = await task
            if character:
                characters.append(character)
            completed += 1

            if completed % 5 == 0 or completed == total:
                print(f"📥 Загружено {completed}/{total} персонажей")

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


async def main():
    """Основная функция загрузки данных"""
    print("🚀 Начало загрузки персонажей Star Wars из SWAPI...")
    print(f"🕐 Время начала: {datetime.now().strftime('%H:%M:%S')}")

    # Инициализация базы данных
    await init_db()

    # Загрузка данных
    async with SWAPILoader() as loader:
        characters = await loader.fetch_all_characters()

        if characters:
            await loader.save_to_database(characters)

            # Вывод статистики
            print("\n" + "=" * 50)
            print("📊 СТАТИСТИКА ЗАГРУЗКИ:")
            print("=" * 50)
            print(f"   • Всего загружено: {len(characters)} персонажей")

            if characters:
                print(f"\n   • Примеры загруженных персонажей:")
                for i, char in enumerate(characters[:3]):
                    print(f"     {i + 1}. {char.name}")
                    print(f"        Планета: {char.homeworld}")
                    print(f"        Фильмы: {char.films[:50]}...")

            # Подробная проверка данных в БД
            async with aiosqlite.connect('starwars.db') as db:
                async with db.execute("SELECT COUNT(*) FROM characters") as cursor:
                    count = await cursor.fetchone()
                    print(f"\n   • В базе данных: {count[0]} записей")

                # Проверяем структуру таблицы
                print(f"\n   • Структура таблицы characters:")
                async with db.execute("PRAGMA table_info(characters)") as cursor:
                    columns = await cursor.fetchall()
                    for col in columns:
                        print(f"      - {col[1]} ({col[2]})")

                # Пример данных
                print(f"\n   • Пример данных из БД:")
                async with db.execute("""
                    SELECT id, name, homeworld, 
                           LENGTH(films) as films_len,
                           LENGTH(starships) as ships_len
                    FROM characters LIMIT 3
                """) as cursor:
                    async for row in cursor:
                        print(f"      ID {row[0]}: {row[1]} с {row[2]}")
                        print(f"        Фильмов: {row[3]} симв, Кораблей: {row[4]} симв")
        else:
            print("❌ Не удалось загрузить персонажей")

    print(f"\n✅ Загрузка завершена в {datetime.now().strftime('%H:%M:%S')}")


if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(main())