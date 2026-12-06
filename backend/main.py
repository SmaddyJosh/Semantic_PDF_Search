

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from google.genai import types
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
VECTORSTORE_DIR = BASE_DIR / "vectorstore"
MAX_DISTANCE = 1.35
GEMINI_MODEL = "gemini-2.5-flash"

load_dotenv(BASE_DIR / ".env")

# Initialize FastAPI
app = FastAPI(title="PDF Semantic Search API")

# Allow React to communicate with FastAPI
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchRequest(BaseModel):
    query: str


# Load the embedding model and connect to the existing Chroma database
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

vectorstore = Chroma(
    persist_directory=str(VECTORSTORE_DIR),
    embedding_function=embeddings,
)


def _get_gemini_client() -> genai.Client:
    """Create a Gemini client using GEMINI_API_KEY from the environment."""
    if not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY is not set in .env or the environment.",
        )
    return genai.Client()


def _generate_grounded_answer(query: str, context_text: str) -> str:
    """Ask Gemini to answer strictly from the retrieved PDF excerpts."""
    client = _get_gemini_client()
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=f"PDF Excerpts:\n{context_text}\n\nQuestion: {query}",
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are a careful assistant answering questions about a PDF. "
                "Answer ONLY using the provided PDF Excerpts. "
                "Do NOT use outside knowledge or guess. "
                "Cite page numbers inline like (Page 6) for every claim. "
                "If the excerpts do not contain enough information, say so clearly."
            ),
            temperature=0.1,
        ),
    )
    return (response.text or "").strip()


def _validate_query(raw_query: str) -> str:
    """Trim and validate a non-empty search query."""
    query = raw_query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query must not be empty.")
    return query


def _format_matches(matches: list[tuple[Any, float]]) -> tuple[list[str], list[dict[str, Any]]]:
    """Format retrieved Chroma documents into prompt context blocks and API payloads."""
    context_blocks = []
    formatted_results = []

    for document, distance in matches:
        page = document.metadata.get("page")
        page_num = page + 1 if isinstance(page, int) else None
        label = f"Page {page_num}" if page_num is not None else "Unknown page"

        context_blocks.append(f"[{label}]\n{document.page_content}")
        formatted_results.append({
            "content": document.page_content,
            "page": page_num,
            "distance": float(distance),
        })

    return context_blocks, formatted_results


@app.post("/search")
def search_documents(request: SearchRequest) -> dict[str, Any]:
    """Retrieve matching PDF chunks using vector similarity search only."""
    query = _validate_query(request.query)
    raw_results = vectorstore.similarity_search_with_score(query, k=3)
    _, formatted_results = _format_matches(raw_results)

    return {
        "query": query,
        "results": formatted_results,
    }


@app.post("/ask")
def ask_documents(request: SearchRequest) -> dict[str, Any]:
    """Retrieve matching PDF chunks and generate a grounded Gemini answer."""
    query = _validate_query(request.query)
    raw_results = vectorstore.similarity_search_with_score(query, k=4)
    relevant = [
        (doc, float(distance))
        for doc, distance in raw_results
        if float(distance) <= MAX_DISTANCE
    ]

    if not relevant:
        return {
            "query": query,
            "answer": "I could not find relevant information in the PDF to answer that question.",
            "results": [],
        }

    context_blocks, formatted_results = _format_matches(relevant)
    answer = _generate_grounded_answer(query, "\n\n---\n\n".join(context_blocks))

    return {
        "query": query,
        "answer": answer,
        "results": formatted_results,
    }


@app.get("/")
def home() -> dict[str, str]:
    """Basic health-check endpoint."""
    return {"message": "PDF Semantic Search API is running!"}
