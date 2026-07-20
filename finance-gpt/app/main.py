import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.schema import ChatRequest, ChatResponse
from app.agent import process_question

app = FastAPI(title="FinanceGPT", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok", "service": "finance-gpt"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    result = await process_question(request.message, request.history)
    return ChatResponse(**result)


@app.get("/suggestions")
def suggestions():
    return {
        "suggestions": [
            "What is the current balance of ACC-001?",
            "Which account has the highest balance?",
            "Show me all fraud alerts from today",
            "How many transactions were completed this week?",
            "Which account had the most transfers?",
            "Show me all failed transfers",
            "What was the total deposit amount today?",
            "Which accounts have HIGH risk fraud alerts?",
            "Show me the last 5 transactions for ACC-002",
            "What is the total balance across all accounts?",
        ]
    }
