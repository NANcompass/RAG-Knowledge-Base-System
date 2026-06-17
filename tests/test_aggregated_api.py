"""
测试聚合接口 - 使用新的业务聚合API
测试文档: tests/test.md
"""
import requests
import hashlib
from typing import List
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
SERVICE_URL = "http://localhost:8020"
EMBEDDING_URL = "http://192.168.0.4:8011/v1"
EMBEDDING_MODEL = "Qwen3-Embedding-8B"
TEST_FILE = "tests/test.md"


def get_embedding(text: str) -> List[float]:
    """Get embedding vector from vLLM service"""
    try:
        response = requests.post(
            f"{EMBEDDING_URL}/embeddings",
            json={"model": EMBEDDING_MODEL, "input": text},
            timeout=30
        )
        if response.status_code == 200:
            result = response.json()
            embedding = result['data'][0]['embedding']
            logger.info(f"  ✓ Generated embedding (dim={len(embedding)})")
            return embedding
        else:
            logger.error(f"  ✗ Failed to get embedding: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"  ✗ Error getting embedding: {e}")
        return None


def read_file_by_paragraphs(file_path: str) -> List[str]:
    """Read markdown file and return each paragraph"""
    paragraphs = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()

        lines = content.split('\n')
        current_para = []

        for line in lines:
            line = line.strip()
            if not line:
                if current_para:
                    para_text = ' '.join(current_para)
                    if para_text and not para_text.startswith('#') and len(para_text) > 20:
                        paragraphs.append(para_text)
                    current_para = []
                continue

            if line.startswith('#') or line.startswith('---') or line.startswith('|'):
                if current_para:
                    para_text = ' '.join(current_para)
                    if para_text and len(para_text) > 20:
                        paragraphs.append(para_text)
                    current_para = []
                continue

            current_para.append(line)

        if current_para:
            para_text = ' '.join(current_para)
            if para_text and len(para_text) > 20:
                paragraphs.append(para_text)

        logger.info(f"Read {len(paragraphs)} paragraphs from {file_path}")
        return paragraphs
    except Exception as e:
        logger.error(f"Error reading file: {e}")
        return []


def test_aggregated_api():
    """Main test function - test aggregated business APIs"""
    logger.info("=" * 80)
    logger.info("测试聚合业务接口 - RAG Knowledge Base System")
    logger.info("=" * 80)

    # Step 1: Initialize all databases
    logger.info("\n[步骤1] 统一初始化所有数据库...")

    # Pre-cleanup: Delete existing document if exists
    doc_id = hashlib.md5(TEST_FILE.encode()).hexdigest()[:16]
    logger.info(f"  预清理: 删除已存在的文档 {doc_id}...")
    try:
        response = requests.delete(f"{SERVICE_URL}/api/documents/{doc_id}")
        if response.status_code == 200:
            logger.info(f"  ✓ 已删除旧文档")
        else:
            logger.info(f"  文档不存在或已删除")
    except Exception as e:
        logger.info(f"  清理跳过: {e}")

    try:
        response = requests.post(f"{SERVICE_URL}/api/init")
        if response.status_code == 200:
            logger.info(f"  ✓ 初始化成功: {response.json()['message']}")
        else:
            logger.error(f"  ✗ 初始化失败: {response.status_code}")
            return
    except Exception as e:
        logger.error(f"  ✗ 初始化错误: {e}")
        return

    # Step 2: Read test data
    logger.info("\n[步骤2] 读取测试数据...")
    test_paragraphs = read_file_by_paragraphs(TEST_FILE)
    if not test_paragraphs:
        logger.error("没有找到测试数据!")
        return

    logger.info(f"  共 {len(test_paragraphs)} 个段落")

    # Step 3: Prepare document and chunks
    logger.info("\n[步骤3] 准备文档和切片数据...")
    doc_name = TEST_FILE.split('/')[-1]

    logger.info(f"  文档ID: {doc_id}")
    logger.info(f"  文档名: {doc_name}")

    # Prepare chunks with embeddings
    chunks = []
    for i, para_content in enumerate(test_paragraphs):
        logger.info(f"\n  处理段落 {i+1}/{len(test_paragraphs)}: {para_content[:60]}...")

        vector = get_embedding(para_content)
        if not vector:
            logger.error(f"  ✗ 向量生成失败，跳过")
            continue

        chunks.append({
            "chunk_id": f"{doc_id}_para_{i}",
            "content": para_content,
            "vector": vector
        })

    logger.info(f"\n  ✓ 共准备 {len(chunks)} 个切片")

    # Step 4: Bulk insert
    logger.info("\n[步骤4] 批量插入文档及切片到三库...")
    request_data = {
        "doc_id": doc_id,
        "doc_name": doc_name,
        "chunks": chunks
    }

    try:
        response = requests.post(
            f"{SERVICE_URL}/api/documents/bulk",
            json=request_data
        )
        if response.status_code == 200:
            result = response.json()
            logger.info(f"  ✓ {result['message']}")
        else:
            logger.error(f"  ✗ 插入失败: {response.status_code} - {response.text}")
            return
    except Exception as e:
        logger.error(f"  ✗ 插入错误: {e}")
        return

    # Step 5: Wait for indexing
    logger.info("\n[步骤5] 等待索引更新...")
    import time
    time.sleep(2)

    # Step 6: Test hybrid search
    logger.info("\n[步骤6] 测试混合检索...")
    test_queries = [
        "AI医疗应用",
        "肺结节检测",
        "联邦学习",
        "药物研发"
    ]

    for query_text in test_queries:
        logger.info(f"\n{'='*60}")
        logger.info(f"查询: '{query_text}'")

        # Get query vector
        query_vector = get_embedding(query_text)
        if not query_vector:
            continue

        # Hybrid search
        search_data = {
            "query_text": query_text,
            "query_vector": query_vector,
            "top_k": 5
        }

        try:
            response = requests.post(
                f"{SERVICE_URL}/api/search/hybrid",
                json=search_data
            )
            if response.status_code == 200:
                result = response.json()
                logger.info(f"\n  ✓ 混合检索返回 {len(result['results'])} 条结果:")

                for i, item in enumerate(result['results'], 1):
                    logger.info(f"\n    结果{i}:")
                    logger.info(f"      chunk_id: {item['chunk_id']}")
                    logger.info(f"      doc_name: {item['doc_name']}")
                    logger.info(f"      content: {item['content'][:80]}...")
                    logger.info(f"      score: {item['score']:.4f}")
                    logger.info(f"      score_type: {item['score_type']}")
            else:
                logger.error(f"  ✗ 检索失败: {response.status_code}")
        except Exception as e:
            logger.error(f"  ✗ 检索错误: {e}")

    # Step 7: Test delete
    # logger.info(f"\n{'='*80}")
    # logger.info("[步骤7] 测试删除文档...")
    # try:
    #     response = requests.delete(f"{SERVICE_URL}/api/documents/{doc_id}")
    #     if response.status_code == 200:
    #         result = response.json()
    #         logger.info(f"  ✓ {result['message']}")
    #     else:
    #         logger.error(f"  ✗ 删除失败: {response.status_code}")
    # except Exception as e:
    #     logger.error(f"  ✗ 删除错误: {e}")

    # logger.info("\n" + "=" * 80)
    # logger.info("✅ 测试完成!")
    # logger.info("=" * 80)


if __name__ == "__main__":
    test_aggregated_api()