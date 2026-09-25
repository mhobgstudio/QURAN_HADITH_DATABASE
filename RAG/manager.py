"""Process manager + reverse proxy for the RAG API server.

Starts the RAG server on demand, stops it on inactivity or explicit request.
Run this once (it stays running). The frontend manages the RAG lifecycle.

Usage:
    python manager.py
"""

import asyncio
import logging
import os
import signal
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] manager: %(message)s",
)
logger = logging.getLogger(__name__)

RAG_DIR = Path(__file__).parent
STATIC_DIR = RAG_DIR / "static"
RAG_PORT = int(os.getenv("RAG_MANAGED_PORT", "8082"))
MANAGER_PORT = int(os.getenv("RAG_MANAGER_PORT", "8080"))
INACTIVITY_TIMEOUT = int(os.getenv("RAG_INACTIVITY_TIMEOUT", "300"))

rag_process: subprocess.Popen | None = None
last_activity: float = 0


# --- Process management ---
def start_rag() -> bool:
    global rag_process, last_activity
    if rag_process is not None and rag_process.poll() is None:
        return True
    env = os.environ.copy()
    env["RAG_API_PORT"] = str(RAG_PORT)
    env["RAG_API_HOST"] = "127.0.0.1"
    try:
        rag_process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "rag_api:app",
             "--host", "127.0.0.1", "--port", str(RAG_PORT),
             "--log-level", "warning"],
            cwd=str(RAG_DIR),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        last_activity = time.time()
        logger.info("started RAG server (pid %d) on port %d", rag_process.pid, RAG_PORT)
        return True
    except Exception as e:
        logger.error("failed to start RAG server: %s", e)
        return False


def stop_rag() -> None:
    global rag_process
    if rag_process is None or rag_process.poll() is not None:
        rag_process = None
        return
    pid = rag_process.pid
    rag_process.terminate()
    try:
        rag_process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        rag_process.kill()
        rag_process.wait()
    rag_process = None
    logger.info("stopped RAG server (pid %d)", pid)


def is_running() -> bool:
    return rag_process is not None and rag_process.poll() is None


async def wait_for_rag(timeout: float = 45.0) -> bool:
    client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{RAG_PORT}")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = await client.get("/health", timeout=2.0)
            if r.status_code == 200:
                await client.aclose()
                return True
        except Exception:
            pass
    await client.aclose()
    return False


# --- Inactivity auto-stop ---
async def _inactivity_loop() -> None:
    while True:
        await asyncio.sleep(30)
        if is_running() and time.time() - last_activity > INACTIVITY_TIMEOUT:
            logger.info("inactivity timeout reached — stopping RAG server")
            stop_rag()


# --- App ---
@asynccontextmanager
async def lifespan(_app: FastAPI):
    task = asyncio.create_task(_inactivity_loop())
    yield
    task.cancel()
    stop_rag()


app = FastAPI(lifespan=lifespan, title="RAG Manager")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

rag_client = httpx.AsyncClient(
    base_url=f"http://127.0.0.1:{RAG_PORT}",
    timeout=120.0,
)


# --- Lifecycle endpoints ---
@app.get("/api/manager/start")
async def manager_start():
    already = is_running()
    if not already:
        start_rag()
    ready = await wait_for_rag()
    return {
        "status": "already_running" if already else ("started" if ready else "starting"),
        "port": RAG_PORT,
        "ready": ready,
    }


@app.get("/api/manager/stop")
async def manager_stop():
    stop_rag()
    return {"status": "stopped"}


@app.get("/api/manager/status")
async def manager_status():
    running = is_running()
    healthy = False
    if running:
        try:
            r = await rag_client.get("/health", timeout=2.0)
            healthy = r.status_code == 200
        except Exception:
            pass
    return {"running": running, "healthy": healthy}


# --- Frontend ---
@app.get("/")
async def root():
    html_path = STATIC_DIR / "index.html"
    if html_path.exists():
        return HTMLResponse(content=html_path.read_text("utf-8"))
    return {"service": "Quran & Hadith RAG Manager", "version": "1.0.0"}


# --- Proxy ---
@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"])
async def proxy(request: Request, path: str):
    global last_activity

    if path.startswith("api/manager/"):
        return JSONResponse({"error": "Not found"}, status_code=404)

    if not is_running():
        return JSONResponse(
            {"error": "RAG server not running. Call /api/manager/start first."},
            status_code=503,
        )

    last_activity = time.time()

    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "content-length")}
    body = await request.body()

    try:
        req = rag_client.build_request(
            request.method, f"/{path}",
            headers=headers, content=body,
        )
        resp = await rag_client.send(req, stream=True)
        return StreamingResponse(
            resp.aiter_bytes(),
            status_code=resp.status_code,
            headers={k: v for k, v in resp.headers.items()
                     if k.lower() not in ("content-encoding", "transfer-encoding",
                                          "content-length")},
        )
    except httpx.ConnectError:
        return JSONResponse({"error": "RAG server unreachable"}, status_code=502)
    except Exception as e:
        logger.error("proxy error: %s", e)
        return JSONResponse({"error": str(e)}, status_code=502)


if __name__ == "__main__":
    uvicorn.run("manager:app", host="0.0.0.0", port=MANAGER_PORT, log_level="info")
