import asyncio
import pytest
from fastapi import HTTPException
from app.services.chat_jobs import ChatJobs, progress


def test_progress_and_owner():
    async def scenario():
        jobs = ChatJobs()
        event = asyncio.Event()
        async def work():
            progress('Consultando modelo')
            await event.wait()
            return {'answer': 'ok'}
        key = jobs.start(1, work)
        await asyncio.sleep(0.01)
        assert jobs.get(key, 1)['stage'] == 'Consultando modelo'
        with pytest.raises(HTTPException): jobs.get(key, 2)
        with pytest.raises(HTTPException): jobs.start(1, work)
        event.set()
        await jobs.jobs[key]['task']
        assert jobs.get(key, 1)['result']['answer'] == 'ok'
    asyncio.run(scenario())


def test_cancel_and_timeout():
    async def scenario():
        jobs = ChatJobs()
        async def work(): await asyncio.sleep(10)
        key = jobs.start(1, work, timeout=.01)
        await jobs.jobs[key]['task']
        assert jobs.get(key, 1)['status'] == 'failed'
        key = jobs.start(1, work)
        jobs.cancel(key, 1)
        assert jobs.get(key, 1)['status'] == 'cancelled'
    asyncio.run(scenario())
