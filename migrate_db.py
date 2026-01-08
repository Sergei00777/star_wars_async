import asyncio
from database import init_db


async def main():
    """Создание таблиц в базе данных"""
    print("🔄 Создание/обновление таблиц в базе данных...")
    await init_db()
    print("✅ База данных успешно инициализирована!")

    # Показываем созданные таблицы
    import aiosqlite
    async with aiosqlite.connect('starwars.db') as db:
        async with db.execute("SELECT name FROM sqlite_master WHERE type='table'") as cursor:
            tables = await cursor.fetchall()
            print(f"\n📋 Созданные таблицы:")
            for table in tables:
                print(f"   • {table[0]}")


if __name__ == "__main__":
    asyncio.run(main())