from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma


#  Initialize FastAPI

app = FastAPI()


#  Allow React to communicate with FastAPI

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Define the incoming request

class SearchRequest(BaseModel):
    query: str


# Load the embedding model

embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)


# Connect to the existing Chroma database

vectorstore = Chroma(
    persist_directory="./vectorstore",
    embedding_function=embeddings
)


#  Create a search endpoint

@app.post("/search")
def search_documents(request: SearchRequest):

    results = vectorstore.similarity_search_with_score(
        request.query,
        k=3
    )

    formatted_results = []

    for document, distance in results:

        page = document.metadata.get("page")

        formatted_results.append({
            "content": document.page_content,
            "page": page + 1 if isinstance(page, int) else None,
            "distance": distance
        })

    return {
        "query": request.query,
        "results": formatted_results
    }


#  Basic health-check endpoint

@app.get("/")
def home():

    return {
        "message": "PDF Semantic Search API is running!"
    }
