
import asyncio
import threading
from unittest.mock import patch

from app.main import app


async def test_lifespan():
    worker_started = threading.Event()

    def fake_worker():
        worker_started.set()

    with patch("app.main.run_worker_loop", side_effect=fake_worker):
        async with app.router.lifespan_context(app):
            print("APPLICATION STARTED")
            assert worker_started.wait(timeout=2)
            print("WORKER THREAD STARTED")

        print("APPLICATION SHUTDOWN COMPLETED")


asyncio.run(test_lifespan())

print("\nWORKER LIFECYCLE TEST PASSED.")
