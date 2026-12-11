import asyncio

import httpx

attempts = 0


async def mock_get(*args, **kwargs):
    global attempts
    attempts += 1

    print(f"Attempt {attempts}: 503 Service Unavailable")

    return httpx.Response(503)


async def main():
    async with httpx.AsyncClient() as client:
        client.get = mock_get

        for attempt in range(3):
            response = await client.get("http://test")

            if response.status_code in (500, 502, 503, 504):
                if attempt < 2:
                    print("Retrying...")
                    await asyncio.sleep(2**attempt)
                    continue

            print("Final status:", response.status_code)
            print("Total attempts:", attempts)
            break


asyncio.run(main())
