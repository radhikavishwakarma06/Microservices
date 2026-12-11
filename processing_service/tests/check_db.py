import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine


async def main():
    url = os.environ["TEST_DATABASE_URL"]
    engine = create_async_engine(url)

    try:
        async with engine.connect() as connection:
            result = await connection.exec_driver_sql("SELECT 1")
            print("Database connection successful:", result.scalar())
    except Exception as exc:
        print("Database connection failed:", type(exc).__name__, str(exc))
    finally:
        await engine.dispose()


asyncio.run(main())
