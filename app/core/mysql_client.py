"""
MySQL database connection and operations using SQLAlchemy
"""
from sqlalchemy import create_engine, Column, String, Integer, BigInteger, Text, JSON, TIMESTAMP, ForeignKey, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime
from typing import Optional, List
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

# Create base class for models
Base = declarative_base()

# Database URL
DATABASE_URL = f"mysql+mysqlconnector://{settings.MYSQL_USER}:{settings.MYSQL_PASSWORD}@{settings.MYSQL_HOST}:{settings.MYSQL_PORT}/{settings.MYSQL_DATABASE}"

# Create engine
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class KnowledgeDocument(Base):
    """Document master table - minimal tracking"""
    __tablename__ = "knowledge_document"

    doc_id = Column(String(64), primary_key=True, comment="Document unique ID (file MD5)")
    kb_id = Column(String(64), index=True, comment="Knowledge base ID")
    doc_name = Column(String(255), nullable=False, comment="File name for frontend display")
    status = Column(String(20), nullable=False, comment="Status: PENDING, SUCCESS, FAILED")

    def to_dict(self):
        return {
            "doc_id": self.doc_id,
            "kb_id": self.kb_id,
            "doc_name": self.doc_name,
            "status": self.status
        }


class KnowledgeChunk(Base):
    """Chunk detail table - minimal storage"""
    __tablename__ = "knowledge_chunk"

    chunk_id = Column(String(64), primary_key=True, comment="Chunk unique ID")
    kb_id = Column(String(64), index=True, comment="Knowledge base ID")
    doc_id = Column(String(64), ForeignKey('knowledge_document.doc_id'), index=True, comment="Associated document ID")
    content = Column(Text, nullable=False, comment="Chunk text content")

    def to_dict(self):
        return {
            "chunk_id": self.chunk_id,
            "kb_id": self.kb_id,
            "doc_id": self.doc_id,
            "content": self.content
        }


def init_db():
    """Initialize database and create tables"""
    try:
        # First, create database if not exists
        import mysql.connector
        conn = mysql.connector.connect(
            host=settings.MYSQL_HOST,
            port=settings.MYSQL_PORT,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {settings.MYSQL_DATABASE}")
        conn.close()
        logger.info(f"Database '{settings.MYSQL_DATABASE}' created or already exists")

        # Then create tables
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Failed to create database tables: {e}")
        raise


def get_db() -> Session:
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class MySQLClient:
    """MySQL client wrapper for knowledge base operations"""

    def __init__(self):
        """Initialize MySQL connection"""
        try:
            # First ensure database exists
            import mysql.connector
            conn = mysql.connector.connect(
                host=settings.MYSQL_HOST,
                port=settings.MYSQL_PORT,
                user=settings.MYSQL_USER,
                password=settings.MYSQL_PASSWORD
            )
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {settings.MYSQL_DATABASE}")
            conn.close()

            # Test connection to the database
            with SessionLocal() as session:
                session.execute(text("SELECT 1"))
            logger.info(f"Connected to MySQL at {settings.MYSQL_HOST}:{settings.MYSQL_PORT}")
        except Exception as e:
            logger.error(f"Failed to initialize MySQL client: {e}")
            raise

    def create_document(self, doc_id: str, kb_id: str, doc_name: str, status: str = "SUCCESS") -> Optional[KnowledgeDocument]:
        """
        Create a new document record (minimal fields)

        Args:
            doc_id: Document unique ID
            kb_id: Knowledge base ID
            doc_name: File name
            status: Document status (PENDING, SUCCESS, FAILED)

        Returns:
            KnowledgeDocument if successful, None otherwise
        """
        try:
            with SessionLocal() as session:
                doc = KnowledgeDocument(
                    doc_id=doc_id,
                    kb_id=kb_id,
                    doc_name=doc_name,
                    status=status
                )
                session.add(doc)
                session.commit()
                session.refresh(doc)
                logger.info(f"Created document: {doc_id} in KB: {kb_id}")
                return doc
        except Exception as e:
            logger.error(f"Failed to create document: {e}")
            return None

    def get_document(self, doc_id: str, kb_id: str) -> Optional[KnowledgeDocument]:
        """Get document by ID and kb_id"""
        try:
            with SessionLocal() as session:
                return session.query(KnowledgeDocument).filter(
                    KnowledgeDocument.doc_id == doc_id,
                    KnowledgeDocument.kb_id == kb_id
                ).first()
        except Exception as e:
            logger.error(f"Failed to get document {doc_id} in KB {kb_id}: {e}")
            return None

    def update_document_status(self, doc_id: str, kb_id: str, status: str) -> bool:
        """Update document status"""
        try:
            with SessionLocal() as session:
                session.query(KnowledgeDocument).filter(
                    KnowledgeDocument.doc_id == doc_id,
                    KnowledgeDocument.kb_id == kb_id
                ).update({"status": status})
                session.commit()
                logger.info(f"Updated document {doc_id} in KB {kb_id} status to {status}")
                return True
        except Exception as e:
            logger.error(f"Failed to update document status: {e}")
            return False

    def delete_document(self, doc_id: str, kb_id: str) -> bool:
        """Delete document and its chunks"""
        try:
            with SessionLocal() as session:
                # Delete chunks first
                session.query(KnowledgeChunk).filter(
                    KnowledgeChunk.doc_id == doc_id,
                    KnowledgeChunk.kb_id == kb_id
                ).delete()
                # Delete document
                session.query(KnowledgeDocument).filter(
                    KnowledgeDocument.doc_id == doc_id,
                    KnowledgeDocument.kb_id == kb_id
                ).delete()
                session.commit()
                logger.info(f"Deleted document: {doc_id} from KB: {kb_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to delete document {doc_id} from KB {kb_id}: {e}")
            return False

    def create_chunk(self, chunk_id: str, kb_id: str, doc_id: str, content: str) -> Optional[KnowledgeChunk]:
        """
        Create a new chunk record (minimal fields)

        Args:
            chunk_id: Chunk unique ID
            kb_id: Knowledge base ID
            doc_id: Associated document ID
            content: Chunk text content

        Returns:
            KnowledgeChunk if successful, None otherwise
        """
        try:
            with SessionLocal() as session:
                chunk = KnowledgeChunk(
                    chunk_id=chunk_id,
                    kb_id=kb_id,
                    doc_id=doc_id,
                    content=content
                )
                session.add(chunk)
                session.commit()
                session.refresh(chunk)
                logger.info(f"Created chunk: {chunk_id} in KB: {kb_id}")
                return chunk
        except Exception as e:
            logger.error(f"Failed to create chunk: {e}")
            return None

    def get_chunk(self, chunk_id: str) -> Optional[KnowledgeChunk]:
        """Get chunk by ID"""
        try:
            with SessionLocal() as session:
                return session.query(KnowledgeChunk).filter(KnowledgeChunk.chunk_id == chunk_id).first()
        except Exception as e:
            logger.error(f"Failed to get chunk {chunk_id}: {e}")
            return None

    def get_chunks_by_doc(self, doc_id: str, kb_id: str) -> List[KnowledgeChunk]:
        """Get all chunks for a document"""
        try:
            with SessionLocal() as session:
                return session.query(KnowledgeChunk).filter(
                    KnowledgeChunk.doc_id == doc_id,
                    KnowledgeChunk.kb_id == kb_id
                ).all()
        except Exception as e:
            logger.error(f"Failed to get chunks for document {doc_id} in KB {kb_id}: {e}")
            return []

    def delete_chunk(self, chunk_id: str) -> bool:
        """Delete chunk by ID"""
        try:
            with SessionLocal() as session:
                session.query(KnowledgeChunk).filter(KnowledgeChunk.chunk_id == chunk_id).delete()
                session.commit()
                logger.info(f"Deleted chunk: {chunk_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to delete chunk {chunk_id}: {e}")
            return False

    def bulk_create_chunks(self, chunks: List[dict]) -> tuple:
        """
        Bulk create chunks

        Args:
            chunks: List of chunk dictionaries

        Returns:
            tuple: (success_count, failed_count)
        """
        try:
            with SessionLocal() as session:
                chunk_objects = [KnowledgeChunk(**chunk) for chunk in chunks]
                session.add_all(chunk_objects)
                session.commit()
                logger.info(f"Bulk created {len(chunk_objects)} chunks")
                return len(chunk_objects), 0
        except Exception as e:
            logger.error(f"Failed to bulk create chunks: {e}")
            return 0, len(chunks)

    def delete_chunks_by_doc(self, doc_id: str, kb_id: str) -> bool:
        """Delete all chunks for a document"""
        try:
            with SessionLocal() as session:
                session.query(KnowledgeChunk).filter(
                    KnowledgeChunk.doc_id == doc_id,
                    KnowledgeChunk.kb_id == kb_id
                ).delete()
                session.commit()
                logger.info(f"Deleted chunks for document: {doc_id} in KB: {kb_id}")
                return True
        except Exception as e:
            logger.error(f"Failed to delete chunks for {doc_id} in KB {kb_id}: {e}")
            return False

    def delete_knowledge_base(self, kb_id: str) -> dict:
        """
        Delete all documents and chunks in a knowledge base

        Args:
            kb_id: Knowledge base ID

        Returns:
            dict: {"success": bool, "deleted_doc_count": int, "deleted_chunk_count": int}
        """
        try:
            with SessionLocal() as session:
                # Count documents and chunks before deletion
                doc_count = session.query(KnowledgeDocument).filter(
                    KnowledgeDocument.kb_id == kb_id
                ).count()
                chunk_count = session.query(KnowledgeChunk).filter(
                    KnowledgeChunk.kb_id == kb_id
                ).count()

                # Delete chunks first
                session.query(KnowledgeChunk).filter(
                    KnowledgeChunk.kb_id == kb_id
                ).delete()

                # Delete documents
                session.query(KnowledgeDocument).filter(
                    KnowledgeDocument.kb_id == kb_id
                ).delete()

                session.commit()
                logger.info(f"Deleted knowledge base {kb_id}: {doc_count} docs, {chunk_count} chunks")

                return {
                    "success": True,
                    "deleted_doc_count": doc_count,
                    "deleted_chunk_count": chunk_count
                }
        except Exception as e:
            logger.error(f"Failed to delete knowledge base {kb_id}: {e}")
            return {
                "success": False,
                "deleted_doc_count": 0,
                "deleted_chunk_count": 0
            }

    def get_document_ids_by_kb(self, kb_id: str) -> List[str]:
        """Get all document IDs in a knowledge base"""
        try:
            with SessionLocal() as session:
                docs = session.query(KnowledgeDocument.doc_id).filter(
                    KnowledgeDocument.kb_id == kb_id
                ).all()
                return [doc[0] for doc in docs]
        except Exception as e:
            logger.error(f"Failed to get document IDs for KB {kb_id}: {e}")
            return []

# Global MySQL client instance
mysql_client = None


def get_mysql_client() -> MySQLClient:
    """Get or create MySQL client instance"""
    global mysql_client
    if mysql_client is None:
        mysql_client = MySQLClient()
    return mysql_client
