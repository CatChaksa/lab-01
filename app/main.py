import asyncio
import time
import hashlib
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response

WAIT = 0.2

async def watchdog():
    while True:
        await asyncio.sleep(1)

@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(watchdog())
    yield
    task.cancel()

app = FastAPI(title="Насіннєва лабораторія", lifespan=lifespan)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(round(process_time * 1000, 2))
    return response

@app.get("/health")
async def health_check():
    return {"status": "ok"}

@app.get("/sync")
async def slow_sync():
    time.sleep(WAIT)
    return {"waited": WAIT}

@app.get("/async")
async def slow_async():
    await asyncio.sleep(WAIT)
    return {"waited": WAIT}

ITERATIONS = 60000

def _hash(text: str) -> str:
    return hashlib.pbkdf2_hmac(
        'sha256', 
        text.encode('utf-8'), 
        b'salt', 
        ITERATIONS
    ).hex()

@app.get("/hash")
async def make_hash(text: str, response: Response) -> dict:
    w0, c0 = time.perf_counter(), time.process_time()
    digest = _hash(text)
    wall = (time.perf_counter() - w0) * 1000
    cpu = (time.process_time() - c0) * 1000
    
    if wall > 0:
        response.headers["X-CPU-Share"] = f"{cpu / wall:.2f}"
    return {"digest": digest}