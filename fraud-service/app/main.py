import os
import threading
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.consumer import FraudDetector
from app.routes.dashboard import router

detector = None


@asynccontextmanager
async def lifespan(app):
    global detector
    detector = FraudDetector()
    thread = threading.Thread(target=detector.run, daemon=True)
    thread.start()
    yield
    if detector:
        detector.consumer.close()


app = FastAPI(title="Fraud Detection Service", version="1.0.0", lifespan=lifespan)

app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "service": "fraud-service"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8001"))
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, reload=False)