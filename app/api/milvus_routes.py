"""
Milvus API endpoints - Vector search index
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app.models.knowledge import (
    ChunkCreateMilvus,
    BulkChunkCreateMilvus,
    VectorSearchQuery,
    SearchResponse,
    InsertResponse,
    BulkInsertResponse
)
from app.services.milvus_service import get_milvus_service

router = APIRouter(prefix="/milvus", tags=["Milvus"])


@router.post("/init", summary="Initialize Milvus collection")
async def initialize_collection() -> Dict[str, Any]:
    """
    Initialize the Milvus collection with vector-only schema for RAG vector chunks
    """
    service = get_milvus_service()
    success = service.initialize_collection()

    if success:
        return {"success": True, "message": "Milvus collection initialized successfully"}
    else:
        raise HTTPException(status_code=500, detail="Failed to initialize Milvus collection")


@router.post("/chunks", response_model=InsertResponse, summary="Insert a chunk for vector search")
async def insert_chunk(chunk: ChunkCreateMilvus):
    """
    Insert a chunk into Milvus for vector search

    **Note**: Only vector and scalar filter fields are stored in Milvus (no text content)

    - **chunk_id**: Chunk unique ID
    - **doc_id**: Document ID
    - **vector**: Embedding vector (generated externally)
    """
    service = get_milvus_service()
    return service.insert_chunk(
        chunk_id=chunk.chunk_id,
        doc_id=chunk.doc_id,
        vector=chunk.vector,
    )


@router.post("/chunks/bulk", response_model=BulkInsertResponse, summary="Bulk insert chunks")
async def bulk_insert_chunks(chunks: BulkChunkCreateMilvus):
    """
    Bulk insert chunks into Milvus for vector search

    **Note**: Only vector and scalar filter fields are stored in Milvus (no text content)
    """
    service = get_milvus_service()

    chunk_data = [
        {
            "chunk_id": chunk.chunk_id,
            "doc_id": chunk.doc_id,
            "vector": chunk.vector
        }
        for chunk in chunks.chunks
    ]

    return service.bulk_insert_chunks(chunk_data)


@router.post("/search", response_model=SearchResponse, summary="Vector similarity search")
async def search_vector(query: VectorSearchQuery):
    """
    Search chunks by vector similarity

    - **vector**: Query vector
    - **top_k**: Number of results to return (default: 10)
    - **filter_expr**: Optional filter expression (e.g., 'doc_id == "xxx"')
    """
    service = get_milvus_service()
    return service.search_vector(query)


@router.get("/chunks/{chunk_id}", summary="Get chunk by ID")
async def get_chunk(chunk_id: str) -> Dict[str, Any]:
    """Get a specific chunk by its ID from Milvus"""
    service = get_milvus_service()
    chunk = service.get_chunk(chunk_id)

    if chunk is None:
        raise HTTPException(status_code=404, detail="Chunk not found in Milvus")

    return chunk


@router.delete("/chunks/{chunk_id}", summary="Delete chunk by ID")
async def delete_chunk(chunk_id: str) -> Dict[str, Any]:
    """Delete a specific chunk by its ID from Milvus"""
    service = get_milvus_service()
    success = service.delete_chunk(chunk_id)

    if success:
        return {"success": True, "message": f"Chunk {chunk_id} deleted from Milvus"}
    else:
        raise HTTPException(status_code=500, detail=f"Failed to delete chunk {chunk_id}")