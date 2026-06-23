"""
聚合业务服务 - 三库同步操作
"""
from typing import List, Dict, Any
import logging

from app.core.mysql_client import get_mysql_client
from app.core.es_client import get_es_client
from app.core.milvus_client import get_milvus_client
from app.models.aggregated import BulkInsertRequest, HybridSearchRequest

logger = logging.getLogger(__name__)


class AggregatedService:
    """聚合业务服务"""

    def __init__(self):
        self.mysql_client = get_mysql_client()
        self.es_client = get_es_client()
        self.milvus_client = get_milvus_client()

    def initialize_all(self) -> bool:
        """
        统一初始化所有数据库

        Returns:
            bool: 成功状态
        """
        try:
            logger.info("开始初始化所有数据库...")

            # 1. 初始化 MySQL
            from app.core.mysql_client import init_db
            init_db()
            logger.info("✓ MySQL 初始化完成")

            # 2. 初始化 Elasticsearch
            self.es_client.create_index()
            logger.info("✓ Elasticsearch 初始化完成")

            # 3. 初始化 Milvus
            self.milvus_client.create_collection()
            logger.info("✓ Milvus 初始化完成")

            logger.info("所有数据库初始化成功")
            return True

        except Exception as e:
            logger.error(f"初始化失败: {e}")
            return False

    def bulk_insert_document(self, request: BulkInsertRequest) -> Dict[str, Any]:
        """
        批量插入文档及切片到三个数据库

        按顺序: MySQL -> ES -> Milvus
        任一步骤失败，MySQL文档状态设为 FAILED

        如果文档ID已存在，先删除旧文档再插入新文档（覆盖更新）

        Args:
            request: 批量插入请求

        Returns:
            结果字典
        """
        kb_id = request.kb_id
        doc_id = request.doc_id
        doc_name = request.doc_name
        chunks = request.chunks

        logger.info(f"开始批量插入文档: {doc_id} 到知识库: {kb_id}, 切片数: {len(chunks)}")

        try:
            # Step 0: 检查文档是否已存在，如果存在则先删除（覆盖更新）
            existing_doc = self.mysql_client.get_document(doc_id=doc_id, kb_id=kb_id)
            if existing_doc:
                logger.info(f"文档 {doc_id} 在知识库 {kb_id} 已存在，执行覆盖更新...")
                # 删除旧文档和切片
                self.mysql_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
                self.mysql_client.delete_document(doc_id=doc_id, kb_id=kb_id)
                self.es_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
                self.milvus_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
                logger.info(f"✓ 已删除旧文档: {doc_id} 从知识库: {kb_id}")

            # Step 1: 创建MySQL文档 (status=SUCCESS)
            success = self.mysql_client.create_document(
                doc_id=doc_id,
                kb_id=kb_id,
                doc_name=doc_name,
                status="SUCCESS"
            )
            if not success:
                raise Exception("MySQL文档创建失败")

            # Step 2: 批量插入MySQL切片
            mysql_chunks = [
                {
                    "chunk_id": chunk["chunk_id"],
                    "kb_id": kb_id,
                    "doc_id": doc_id,
                    "content": chunk["content"]
                }
                for chunk in chunks
            ]
            success, _ = self.mysql_client.bulk_create_chunks(mysql_chunks)
            if success == 0:
                raise Exception("MySQL切片插入失败")

            # Step 3: 批量插入ES切片 (含kb_id和doc_name)
            es_chunks = [
                {
                    "chunk_id": chunk["chunk_id"],
                    "kb_id": kb_id,
                    "doc_id": doc_id,
                    "doc_name": doc_name,
                    "content": chunk["content"]
                }
                for chunk in chunks
            ]
            success, _ = self.es_client.bulk_insert_chunks(es_chunks)
            if success == 0:
                raise Exception("ES切片插入失败")

            # Step 4: 批量插入Milvus向量 (含kb_id和doc_name)
            milvus_chunks = [
                {
                    "chunk_id": chunk["chunk_id"],
                    "kb_id": kb_id,
                    "doc_id": doc_id,
                    "doc_name": doc_name,
                    "vector": chunk["vector"]
                }
                for chunk in chunks
            ]
            success, _ = self.milvus_client.bulk_insert_chunks(milvus_chunks)
            if success == 0:
                raise Exception("Milvus向量插入失败")

            logger.info(f"✓ 文档 {doc_id} 插入知识库 {kb_id} 成功")
            return {"success": True, "message": "Bulk insert completed."}

        except Exception as e:
            logger.error(f"批量插入失败: {e}")
            # 将MySQL文档状态设为FAILED
            self.mysql_client.update_document_status(doc_id=doc_id, kb_id=kb_id, status="FAILED")
            return {"success": False, "message": f"Bulk insert failed: {str(e)}"}

    def hybrid_search(self, request: HybridSearchRequest) -> Dict[str, Any]:
        """
        混合检索 - ES文本检索 + Milvus向量检索

        去重逻辑:
        1. ES结果已包含content, doc_name, kb_id
        2. Milvus结果已包含doc_name, kb_id，但无content
        3. 按chunk_id去重，优先保留ES结果
        4. 对纯Milvus结果，从MySQL批量补全content

        Args:
            request: 混合检索请求

        Returns:
            检索结果
        """
        kb_ids = request.get_kb_ids()  # 获取知识库ID列表
        query_text = request.query_text
        query_vector = request.query_vector
        top_k = request.top_k

        logger.info(f"混合检索: 知识库={kb_ids}, query='{query_text}', top_k={top_k}")

        try:
            # Step 1: ES文本检索（过滤kb_ids列表）
            es_results = self.es_client.search_text(
                query_text=query_text,
                kb_ids=kb_ids,
                top_k=top_k
            )
            logger.info(f"ES检索返回: {len(es_results)} 条")

            # Step 2: Milvus向量检索（过滤kb_ids列表）
            milvus_results = self.milvus_client.search_vector(
                query_vector=query_vector,
                kb_ids=kb_ids,
                top_k=top_k
            )
            logger.info(f"Milvus检索返回: {len(milvus_results)} 条")

            # Step 3: 按chunk_id去重
            seen_chunk_ids = set()
            results = []

            # 优先处理ES结果 (已包含content)
            for item in es_results:
                chunk_id = item["chunk_id"]
                if chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(chunk_id)
                    results.append({
                        "chunk_id": chunk_id,
                        "doc_id": item["doc_id"],
                        "kb_id": item["kb_id"],
                        "doc_name": item["doc_name"],
                        "content": item["content"],
                        "score": item["score"],
                        "score_type": "es_score"
                    })

            # 处理Milvus结果
            milvus_only_chunks = []
            for item in milvus_results:
                chunk_id = item["chunk_id"]
                if chunk_id not in seen_chunk_ids:
                    seen_chunk_ids.add(chunk_id)
                    milvus_only_chunks.append({
                        "chunk_id": chunk_id,
                        "doc_id": item["doc_id"],
                        "kb_id": item["kb_id"],
                        "doc_name": item["doc_name"],
                        "distance": item["distance"]
                    })

            # Step 4: 从MySQL批量补全Milvus结果的content
            if milvus_only_chunks:
                for chunk_info in milvus_only_chunks:
                    chunk = self.mysql_client.get_chunk(chunk_info["chunk_id"])
                    content = chunk.content if chunk else ""

                    results.append({
                        "chunk_id": chunk_info["chunk_id"],
                        "doc_id": chunk_info["doc_id"],
                        "kb_id": chunk_info["kb_id"],
                        "doc_name": chunk_info["doc_name"],
                        "content": content,
                        "score": chunk_info["distance"],
                        "score_type": "milvus_score"
                    })

            logger.info(f"去重后结果: {len(results)} 条")
            return {"results": results}

        except Exception as e:
            logger.error(f"混合检索失败: {e}")
            return {"results": []}

    def delete_document(self, doc_id: str, kb_id: str) -> Dict[str, Any]:
        """
        删除文档及所有切片

        流程:
        1. 删除MySQL切片 (先删除切片，因为有外键约束)
        2. 删除MySQL文档记录
        3. 删除ES切片
        4. 删除Milvus切片

        Args:
            doc_id: 文档ID
            kb_id: 知识库ID

        Returns:
            结果字典
        """
        logger.info(f"开始删除文档: {doc_id} 从知识库: {kb_id}")

        try:
            # Step 1: 删除MySQL切片
            success = self.mysql_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
            if success:
                logger.info(f"✓ MySQL切片已删除")
            else:
                logger.warning(f"MySQL切片删除失败或不存在: {doc_id}")

            # Step 2: 删除MySQL文档记录
            success = self.mysql_client.delete_document(doc_id=doc_id, kb_id=kb_id)
            if success:
                logger.info(f"✓ MySQL文档记录已删除")
            else:
                logger.warning(f"MySQL文档删除失败或不存在: {doc_id}")

            # Step 3: 删除ES切片
            self.es_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
            logger.info(f"✓ ES切片已删除")

            # Step 4: 删除Milvus切片
            self.milvus_client.delete_chunks_by_doc(doc_id=doc_id, kb_id=kb_id)
            logger.info(f"✓ Milvus切片已删除")

            return {
                "success": True,
                "message": "Document and related chunks deleted from all databases."
            }

        except Exception as e:
            logger.error(f"删除文档失败: {e}")
            return {"success": False, "message": f"Delete failed: {str(e)}"}

    def batch_delete_documents(self, kb_id: str, doc_ids: List[str]) -> Dict[str, Any]:
        """
        批量删除文档

        Args:
            kb_id: 知识库ID
            doc_ids: 文档ID列表

        Returns:
            结果字典
        """
        logger.info(f"开始批量删除文档: {len(doc_ids)} 个文档，知识库: {kb_id}")

        success_count = 0
        failed_count = 0
        failed_docs = []

        for doc_id in doc_ids:
            try:
                result = self.delete_document(doc_id=doc_id, kb_id=kb_id)
                if result["success"]:
                    success_count += 1
                else:
                    failed_count += 1
                    failed_docs.append(doc_id)
            except Exception as e:
                logger.error(f"删除文档 {doc_id} 失败: {e}")
                failed_count += 1
                failed_docs.append(doc_id)

        logger.info(f"批量删除完成: 成功 {success_count}, 失败 {failed_count}")

        return {
            "success": True,
            "success_count": success_count,
            "failed_count": failed_count,
            "failed_docs": failed_docs,
            "message": f"Batch delete completed: {success_count} successful, {failed_count} failed"
        }

    def delete_knowledge_base(self, kb_id: str) -> Dict[str, Any]:
        """
        删除整个知识库（删除该知识库下的所有文档和切片）

        流程:
        1. 删除MySQL中该知识库的所有文档和切片
        2. 删除ES中该知识库的所有切片
        3. 删除Milvus中该知识库的所有向量

        Args:
            kb_id: 知识库ID

        Returns:
            结果字典
        """
        logger.info(f"开始删除知识库: {kb_id}")

        try:
            # Step 1: 删除MySQL中的知识库数据
            mysql_result = self.mysql_client.delete_knowledge_base(kb_id)
            if not mysql_result["success"]:
                raise Exception("MySQL知识库删除失败")

            deleted_doc_count = mysql_result["deleted_doc_count"]
            deleted_chunk_count = mysql_result["deleted_chunk_count"]
            logger.info(f"✓ MySQL已删除 {deleted_doc_count} 个文档, {deleted_chunk_count} 个切片")

            # Step 2: 删除ES中的知识库数据
            es_deleted = self.es_client.delete_knowledge_base(kb_id)
            logger.info(f"✓ ES已删除 {es_deleted} 个切片")

            # Step 3: 删除Milvus中的知识库数据
            self.milvus_client.delete_knowledge_base(kb_id)
            logger.info(f"✓ Milvus已删除知识库数据")

            logger.info(f"知识库 {kb_id} 删除成功")

            return {
                "success": True,
                "deleted_doc_count": deleted_doc_count,
                "deleted_chunk_count": deleted_chunk_count,
                "message": f"Knowledge base deleted: {deleted_doc_count} documents, {deleted_chunk_count} chunks removed"
            }

        except Exception as e:
            logger.error(f"删除知识库失败: {e}")
            return {
                "success": False,
                "deleted_doc_count": 0,
                "deleted_chunk_count": 0,
                "message": f"Delete knowledge base failed: {str(e)}"
            }


# 全局实例
_aggregated_service = None


def get_aggregated_service() -> AggregatedService:
    """获取聚合服务实例"""
    global _aggregated_service
    if _aggregated_service is None:
        _aggregated_service = AggregatedService()
    return _aggregated_service