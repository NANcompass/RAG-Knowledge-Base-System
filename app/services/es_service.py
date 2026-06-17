"""
Elasticsearch service layer - Text search index
"""
from typing import List, Dict, Any, Optional
import logging

from app.core.es_client import get_es_client
from app.models.knowledge import (
    TextSearchQuery,
    SearchResult,
    SearchResponse,
    InsertResponse,
    BulkInsertResponse
)

logger = logging.getLogger(__name__)


class ESService:
    """Elasticsearch service for text search operations"""

    def __init__(self):
        self.client = get_es_client()

    def initialize_index(self) -> bool:
        """Initialize the Elasticsearch index"""
        return self.client.create_index()

    def insert_chunk(self, chunk_id: str, doc_id: str, content: str) -> InsertResponse:
        """
        Insert a chunk into ES for text search

        Args:
            chunk_id: Chunk unique ID
            doc_id: Document ID
            content: Text content

        Returns:
            InsertResponse with result
        """
        try:
            success = self.client.insert_chunk(chunk_id, doc_id, content)

            if success:
                return InsertResponse(
                    success=True,
                    id=chunk_id,
                    message="Chunk inserted into ES successfully"
                )
            else:
                return InsertResponse(
                    success=False,
                    message="Failed to insert chunk into ES"
                )

        except Exception as e:
            logger.error(f"Error inserting chunk into ES: {e}")
            return InsertResponse(success=False, message=f"Error: {str(e)}")

    def bulk_insert_chunks(self, chunks: List[Dict[str, Any]]) -> BulkInsertResponse:
        """
        Bulk insert chunks into ES

        Args:
            chunks: List of chunk dictionaries

        Returns:
            BulkInsertResponse with result
        """
        try:
            success_count, failed_count = self.client.bulk_insert_chunks(chunks)

            return BulkInsertResponse(
                success=success_count > 0,
                success_count=success_count,
                failed_count=failed_count,
                ids=[chunk["chunk_id"] for chunk in chunks] if success_count > 0 else None,
                message=f"ES bulk insert completed: {success_count} successful, {failed_count} failed"
            )

        except Exception as e:
            logger.error(f"Error in ES bulk insert: {e}")
            return BulkInsertResponse(
                success=False,
                success_count=0,
                failed_count=len(chunks),
                message=f"Error: {str(e)}"
            )

    def search_text(self, query: TextSearchQuery) -> SearchResponse:
        """
        Search chunks by text

        Args:
            query: Text search query

        Returns:
            SearchResponse with results
        """
        try:
            filter_dict = {}
            if query.doc_id:
                filter_dict["doc_id"] = query.doc_id

            results = self.client.search_text(
                query_text=query.query,
                top_k=query.top_k,
                filter_dict=filter_dict if filter_dict else None
            )

            search_results = [
                SearchResult(
                    chunk_id=r["chunk_id"],
                    doc_id=r["doc_id"],
                    content=r["content"],
                    score=r["score"],
                    search_type="text"
                )
                for r in results
            ]

            return SearchResponse(
                results=search_results,
                total=len(search_results),
                search_type="text"
            )

        except Exception as e:
            logger.error(f"Error searching text in ES: {e}")
            return SearchResponse(results=[], total=0, search_type="text")

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """Get a chunk by ID"""
        return self.client.get_chunk(chunk_id)

    def delete_chunk(self, chunk_id: str) -> bool:
        """Delete a chunk by ID"""
        return self.client.delete_chunk(chunk_id)


# Global ES service instance
es_service = None


def get_es_service() -> ESService:
    """Get or create ES service instance"""
    global es_service
    if es_service is None:
        es_service = ESService()
    return es_service