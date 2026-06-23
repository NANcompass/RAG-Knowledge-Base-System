"""
Elasticsearch database connection and operations
Text search index only - no vector fields
"""
from elasticsearch import Elasticsearch
from elasticsearch.exceptions import ApiError
from typing import List, Dict, Any, Optional
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


class ESClient:
    """Elasticsearch client wrapper for text search only"""

    def __init__(self):
        """Initialize Elasticsearch connection"""
        try:
            if settings.ES_USER and settings.ES_PASSWORD:
                self.client = Elasticsearch(
                    [f"http://{settings.ES_HOST}:{settings.ES_PORT}"],
                    basic_auth=(settings.ES_USER, settings.ES_PASSWORD)
                )
            else:
                self.client = Elasticsearch(
                    [f"http://{settings.ES_HOST}:{settings.ES_PORT}"]
                )

            # Test connection
            if not self.client.ping():
                raise ConnectionError("Failed to connect to Elasticsearch")

            logger.info(f"Connected to Elasticsearch at {settings.ES_HOST}:{settings.ES_PORT}")

        except Exception as e:
            logger.error(f"Failed to initialize Elasticsearch client: {e}")
            raise

    def create_index(self, index_name: str = None) -> bool:
        """
        Create an index with RAG-optimized mappings for text search only

        Args:
            index_name: Name of the index (uses default from settings if not provided)

        Returns:
            bool: Success status
        """
        if index_name is None:
            index_name = settings.ES_INDEX

        try:
            if self.client.indices.exists(index=index_name):
                logger.info(f"Index already exists: {index_name}")
                return True

            # Define mappings for RAG knowledge chunks - minimal fields with doc_name redundancy
            # According to instruction.md: chunk_id, doc_id, kb_id, doc_name, content
            mappings = {
                "mappings": {
                    "properties": {
                        "chunk_id": {
                            "type": "keyword"
                        },
                        "doc_id": {
                            "type": "keyword"
                        },
                        "kb_id": {
                            "type": "keyword"
                        },
                        "doc_name": {
                            "type": "keyword"
                        },
                        "content": {
                            "type": "text",
                            "analyzer": "ik_max_word",
                            "search_analyzer": "ik_smart"
                        }
                    }
                }
            }

            self.client.indices.create(index=index_name, body=mappings)
            logger.info(f"Created index: {index_name} with text-only mappings")
            return True

        except ApiError as e:
            logger.error(f"Failed to create index {index_name}: {e}")
            return False

    def insert_chunk(self, chunk_id: str, doc_id: str, kb_id: str, doc_name: str, content: str) -> bool:
        """
        Insert a chunk for text search

        Args:
            chunk_id: Chunk unique ID
            doc_id: Document ID
            kb_id: Knowledge base ID
            doc_name: Document name (redundant for retrieval)
            content: Text content

        Returns:
            bool: Success status
        """
        try:
            doc = {
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "kb_id": kb_id,
                "doc_name": doc_name,
                "content": content
            }

            result = self.client.index(
                index=settings.ES_INDEX,
                body=doc,
                id=chunk_id
            )

            logger.info(f"Inserted chunk into ES: {chunk_id} in KB: {kb_id}")
            return True

        except ApiError as e:
            logger.error(f"Failed to insert chunk {chunk_id}: {e}")
            return False

    def bulk_insert_chunks(self, chunks: List[Dict[str, Any]]) -> tuple:
        """
        Bulk insert chunks

        Args:
            chunks: List of chunk dictionaries with chunk_id, doc_id, kb_id, doc_name, content

        Returns:
            tuple: (success_count, failed_count)
        """
        try:
            from elasticsearch.helpers import bulk

            actions = [
                {
                    "_index": settings.ES_INDEX,
                    "_id": chunk["chunk_id"],
                    "_source": {
                        "chunk_id": chunk["chunk_id"],
                        "doc_id": chunk["doc_id"],
                        "kb_id": chunk["kb_id"],
                        "doc_name": chunk["doc_name"],
                        "content": chunk["content"]
                    }
                }
                for chunk in chunks
            ]

            success, failed = bulk(self.client, actions, stats_only=True)
            logger.info(f"ES bulk insert: {success} successful, {failed} failed")
            return success, failed

        except ApiError as e:
            logger.error(f"Failed to bulk insert chunks to ES: {e}")
            return 0, len(chunks)

    def search_text(self, query_text: str, kb_ids: List[str], top_k: int = 10, filter_dict: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """
        Search chunks by text within knowledge bases

        Args:
            query_text: Text query
            kb_ids: Knowledge base IDs (list, required filter)
            top_k: Number of results
            filter_dict: Optional additional filters (e.g., {"doc_id": "xxx"})

        Returns:
            List of search results
        """
        try:
            query = {
                "query": {
                    "bool": {
                        "must": [
                            {
                                "match": {
                                    "content": {
                                        "query": query_text,
                                        "operator": "or"
                                    }
                                }
                            }
                        ],
                        "filter": [
                            {"terms": {"kb_id": kb_ids}}
                        ]
                    }
                }
            }

            # Add additional filters if provided
            if filter_dict:
                for key, value in filter_dict.items():
                    query["query"]["bool"]["filter"].append({"term": {key: value}})

            result = self.client.search(
                index=settings.ES_INDEX,
                body=query,
                size=top_k
            )

            hits = result['hits']['hits']
            results = []
            for hit in hits:
                source = hit['_source']
                results.append({
                    "chunk_id": source['chunk_id'],
                    "doc_id": source['doc_id'],
                    "kb_id": source['kb_id'],
                    "doc_name": source['doc_name'],
                    "content": source['content'],
                    "score": hit['_score']
                })

            logger.info(f"ES text search returned {len(results)} results from KB: {kb_ids}")
            return results

        except ApiError as e:
            logger.error(f"Failed to search text in ES: {e}")
            return []

    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a chunk by ID

        Args:
            chunk_id: Chunk ID

        Returns:
            Chunk if found, None otherwise
        """
        try:
            result = self.client.get(index=settings.ES_INDEX, id=chunk_id)
            return result['_source']
        except ApiError as e:
            logger.error(f"Failed to get chunk {chunk_id} from ES: {e}")
            return None

    def delete_chunk(self, chunk_id: str) -> bool:
        """
        Delete a chunk by ID

        Args:
            chunk_id: Chunk ID

        Returns:
            bool: Success status
        """
        try:
            self.client.delete(index=settings.ES_INDEX, id=chunk_id)
            logger.info(f"Deleted chunk from ES: {chunk_id}")
            return True
        except ApiError as e:
            logger.error(f"Failed to delete chunk {chunk_id} from ES: {e}")
            return False

    def close(self):
        """Close the Elasticsearch connection"""
        if self.client:
            self.client.close()
            logger.info("Elasticsearch connection closed")

    def delete_chunks_by_doc(self, doc_id: str, kb_id: str) -> bool:
        """Delete all chunks for a document in a knowledge base"""
        try:
            query = {
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"doc_id": doc_id}},
                            {"term": {"kb_id": kb_id}}
                        ]
                    }
                }
            }
            self.client.delete_by_query(index=settings.ES_INDEX, body=query)
            logger.info(f"Deleted chunks for document: {doc_id} in KB: {kb_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete chunks for {doc_id} in KB {kb_id}: {e}")
            return False

    def delete_knowledge_base(self, kb_id: str) -> int:
        """
        Delete all chunks in a knowledge base

        Args:
            kb_id: Knowledge base ID

        Returns:
            int: Number of deleted documents
        """
        try:
            query = {
                "query": {
                    "term": {"kb_id": kb_id}
                }
            }
            result = self.client.delete_by_query(index=settings.ES_INDEX, body=query)
            deleted = result.get('deleted', 0)
            logger.info(f"Deleted {deleted} chunks from knowledge base: {kb_id}")
            return deleted
        except Exception as e:
            logger.error(f"Failed to delete knowledge base {kb_id}: {e}")
            return 0

    def close(self):
        """Close the Elasticsearch connection"""
        if self.client:
            self.client.close()
            logger.info("Elasticsearch connection closed")


# Global ES client instance
es_client = None


def get_es_client() -> ESClient:
    """Get or create ES client instance"""
    global es_client
    if es_client is None:
        es_client = ESClient()
    return es_client
