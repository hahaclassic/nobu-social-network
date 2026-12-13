import asyncio
import logging
from collections.abc import Awaitable, Callable

from gigachat import GigaChat

from infrastructure.analysis import GigaChatAnalyzer
from infrastructure.db import cache, config, engine

from .analysis import analyze_batch
from .feed import fanout

log = logging.getLogger(__name__)


IDLE_POLL_SECONDS = 0.5
ERROR_RETRY_SECONDS = 2


async def poll(task: Callable[..., Awaitable[bool]], *args) -> None:
    while True:
        try:
            if not await task(*args):
                await asyncio.sleep(IDLE_POLL_SECONDS)
        except Exception as error:
            log.error("%s failed: %s", task.__name__, type(error).__name__)
            await asyncio.sleep(ERROR_RETRY_SECONDS)


async def run_analysis() -> None:
    while True:
        try:
            async with GigaChat(
                credentials=config.gigachat_credentials.strip(),
                model="GigaChat-2",
                scope="GIGACHAT_API_PERS",
                verify_ssl_certs=True,
            ) as client:
                await poll(analyze_batch, GigaChatAnalyzer(client))
        except Exception as error:
            log.warning("Analyzer unavailable: %s", type(error).__name__)
            await asyncio.sleep(60)


async def main() -> None:
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(poll(fanout))
            if config.analysis_enabled:
                group.create_task(run_analysis())
    finally:
        await cache.aclose()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
