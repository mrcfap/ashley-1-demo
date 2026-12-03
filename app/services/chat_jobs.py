"""Bounded, owner-scoped asynchronous chat jobs (single process)."""
import asyncio
import time
import uuid
from contextvars import ContextVar
from fastapi import HTTPException

current_job = ContextVar('current_chat_job', default=None)


def progress(stage):
    job = current_job.get()
    if job is not None:
        job['stage'] = stage


class ChatJobs:
    def __init__(self, limit=8, ttl=900):
        self.jobs = {}
        self.limit = limit
        self.ttl = ttl

    def start(self, owner, work, timeout=600):
        now = time.monotonic()
        for key, job in list(self.jobs.items()):
            if job.get('finished', now) + self.ttl < now:
                del self.jobs[key]
        active = [j for j in self.jobs.values() if j['status'] in ('queued', 'running')]
        if len(active) >= self.limit or any(j['owner'] == owner for j in active):
            raise HTTPException(429, 'Já existe uma tarefa em andamento ou o servidor está ocupado.')
        if len(self.jobs) >= 256:
            raise HTTPException(429, 'Fila temporariamente cheia.')
        key = uuid.uuid4().hex
        job = dict(owner=owner, status='queued', stage='Solicitação recebida', started=now)
        self.jobs[key] = job
        async def run():
            token = current_job.set(job)
            try:
                job.update(status='running', stage='Preparando solicitação')
                job['result'] = await asyncio.wait_for(work(), timeout=timeout)
                job.update(status='completed', stage='Resposta concluída')
            except asyncio.CancelledError:
                job.update(status='cancelled', stage='Acompanhamento cancelado')
                raise
            except HTTPException as exc:
                job.update(status='failed', stage='Falha no processamento', error=str(exc.detail))
            except asyncio.TimeoutError:
                job.update(status='failed', stage='Limite total da tarefa atingido', error='A tarefa excedeu o limite total de processamento.')
            except Exception:
                job.update(status='failed', stage='Falha no processamento', error='Falha interna ao processar a tarefa.')
            finally:
                job['finished'] = time.monotonic()
                current_job.reset(token)
        job['task'] = asyncio.create_task(run())
        return key

    def get(self, key, owner):
        job = self.jobs.get(key)
        if job is None or job['owner'] != owner:
            raise HTTPException(404, 'Tarefa não encontrada ou expirada.')
        return {k: v for k, v in job.items() if k in ('status', 'stage', 'result', 'error')}

    def cancel(self, key, owner):
        self.get(key, owner)
        job = self.jobs[key]
        if job['status'] in ('queued', 'running'):
            job.update(status='cancelled', stage='Acompanhamento cancelado', finished=time.monotonic())
            job['task'].cancel()
        return self.get(key, owner)
