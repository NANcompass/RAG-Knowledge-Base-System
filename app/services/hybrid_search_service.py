"""
Hybrid search service - Combines ES text search and Milvus vector search
"""
from typing import List, Dict, Any, Optional
import logging

from app.services.mysql_service import get_mysql_service
from app.services.es_service import get_es_service
from app.services.milvus_service import get_milvus_service
from app.models.knowledge import (
    HybridSearchQuery,
    SearchResult,
    SearchResponse
)

logger = logging.getLogger(__name__)


class HybridSearchService:
    """Hybrid search service combining text and vector search"""

    def __init__(self):
        self.mysql_service = get_mysql_service()
        self.es_service = get_es_service()
        self.milvus_service = get_milvus_service()

    def hybrid_search(self, query: HybridSearchQuery) -> SearchResponse:
        """
        Perform hybrid search: query ES for text match and Milvus for vector similarity,
        then deduplicate and merge results

        Args:
            query: Hybrid search query with both text and vector

        Returns:
            SearchResponse with deduplicated results
        """
        try:
            # Step 1: Text search in ES
            from app.models.knowledge import TextSearchQuery
            text_query = TextSearchQuery(
                query=query.query_text,
                top_k=query.top_k,
                doc_id=query.doc_id
            )
            es_results = self.es_service.search_text(text_query)

            # Step 2: Vector search in Milvus
            from app.models.knowledge import VectorSearchQuery
            filter_expr = f'doc_id == "{query.doc_id}"' if query.doc_id else None
            vector_query = VectorSearchQuery(
                vector=query.query_vector,
                top_k=query.top_k,
                filter_expr=filter_expr
            )
            milvus_results = self.milvus_service.search_vector(vector_query)

            # Step 3: Merge and deduplicate results
            # Use chunk_id as the deduplication key
            seen_chunk_ids = set()
            merged_results = []

            # Add ES results first (text search)
            for result in es_results.results:
                if result.chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(result.chunk_id)
                    merged_results.append(result)

            # Add Milvus results (vector search)
            for result in milvus_results.results:
                if result.chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(result.chunk_id)
                    # Milvus doesn't have content, fetch from MySQL
                    chunk = self.mysql_service.get_chunk(result.chunk_id)
                    if chunk:
                        result.content = chunk.content
                        result.metadata = chunk.metadata
                    merged_results.append(result)

            # Step 4: Enrich results with full content from MySQL
            final_results = []
            for result in merged_results:
                # Fetch complete chunk data from MySQL (the single source of truth)
                chunk = self.mysql_service.get_chunk(result.chunk_id)
                if chunk:
                    final_results.append(SearchResult(
                        chunk_id=result.chunk_id,
                        doc_id=result.doc_id,
                        content=chunk.content,  # Get full content from MySQL
                        metadata=chunk.metadata,
                        score=result.score,
                        search_type=result.search_type
                    ))

            logger.info(f"Hybrid search returned {len(final_results)} unique results")

            return SearchResponse(
                results=final_results,
                total=len(final_results),
                search_type="hybrid"
            )

        except Exception as e:
            logger.error(f"Error in hybrid search: {e}")
            return SearchResponse(results=[], total=0, search_type="hybrid")


# Global hybrid search service instance
hybrid_search_service = None


def get_hybrid_search_service() -> HybridSearchService:
    """Get or create hybrid search service instance"""
    global hybrid_search_service
    if hybrid_search_service is None:
        hybrid_search_service = HybridSearchService()
    return hybrid_search_service