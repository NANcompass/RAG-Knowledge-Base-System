"""
Hybrid search API endpoints - Combines ES and Milvus search
"""
from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app.models.knowledge import HybridSearchQuery, SearchResponse
from app.services.hybrid_search_service import get_hybrid_search_service

router = APIRouter(prefix="/search", tags=["Hybrid Search"])


@router.post("/hybrid", response_model=SearchResponse, summary="Hybrid search (ES + Milvus)")
async def hybrid_search(query: HybridSearchQuery):
    """
    Perform hybrid search: query ES for text match and Milvus for vector similarity,
    then deduplicate and merge results

    **How it works**:
    1. Query Elasticsearch for text matches
    2. Query Milvus for vector similarity
    3. Merge and deduplicate results by chunk_id
    4. Enrich results with full content from MySQL (the single source of truth)

    - **query_text**: Text query for Elasticsearch
    - **query_vector**: Query vector for Milvus
    - **top_k**: Number of results per database (default: 10)
    - **doc_id**: Filter by document ID (optional)
    """
    service = get_hybrid_search_service()
    return service.hybrid_search(query)