from contextlib import asynccontextmanager
from functools import cache
from io import BytesIO

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from faster_whisper import WhisperModel
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from agent import ask
from rag import index_policies


@asynccontextmanager
async def lifespan(app):
    index_policies()
    yield


app = FastAPI(title="Deskbuddy", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.exception_handler(RequestValidationError)
async def invalid_question(request, exc):
    # Validation errors would otherwise include the original, unmasked input.
    return JSONResponse(status_code=422, content={"detail": "Enter a question of 1 to 500 characters."})


@app.post("/ask")
async def chat(message: Question):
    return await ask(message.question)


@cache
def speech_model():
    return WhisperModel("models/whisper", device="cpu", compute_type="int8", cpu_threads=3)


def transcribe(audio):
    parts, _ = speech_model().transcribe(BytesIO(audio), language="en", beam_size=3)
    return " ".join(part.text.strip() for part in parts)


@app.post("/voice")
async def voice(request: Request):
    if not request.headers.get("content-type", "").startswith("audio/"):
        raise HTTPException(415, "Please send an audio recording.")
    audio = bytearray()
    async for chunk in request.stream():
        audio.extend(chunk)
        if len(audio) > 2_000_000:
            raise HTTPException(413, "Please keep your recording under 2 MB.")
    try:
        question = await run_in_threadpool(transcribe, audio)
    except (ValueError, RuntimeError, OSError, EOFError):
        raise HTTPException(400, "Could not read the recording. Please try again.")
    if not question or len(question) > 500:
        raise HTTPException(400, "Please ask one short question and try again.")
    return await ask(question)


app.mount("/", StaticFiles(directory="static", html=True), name="static")
