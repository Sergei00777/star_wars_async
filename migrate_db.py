import asyncio
from database import init_db

async def main():
    """Создание таблиц в базе данных"""
    print("🔄 Создание таблиц в базе данных...")
    await init_db()
    print("✅ База данных успешно инициализирована!")

if __name__ == "__main__":
    asyncio.run(main())