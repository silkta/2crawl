from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import uvicorn
import os
import json
import hashlib
from datetime import datetime

# 匯入 crawl4ai 相關模組
try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
    from crawl4ai.extraction_strategy import LLMExtractionStrategy, JsonCssExtractionStrategy
except ImportError:
    print("請確保已安裝 crawl4ai 套件")
    exit(1)

# 匯入其他必要模組
try:
    import redis
    from sentence_transformers import SentenceTransformer
    from sklearn.metrics.pairwise import cosine_similarity
    import numpy as np
except ImportError as e:
    print(f"缺少必要的套件: {e}")
    exit(1)

app = FastAPI(title="Crawl4AI Docker Service", description="OpenWebUI 規範的外部工具 Docker 容器，用於 crawl4ai")

# 初始化快取
redis_client = None
try:
    redis_host = os.environ.get("REDIS_HOST", "localhost")
    redis_port = int(os.environ.get("REDIS_PORT", 6379))
    redis_client = redis.Redis(host=redis_host, port=redis_port, db=0)
    redis_client.ping()
    print("Redis 快取連接成功")
except Exception as e:
    print(f"Redis 快取連接失敗: {e}")

# 初始化向量化模型
embedding_model = None
try:
    model_name = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    embedding_model = SentenceTransformer(model_name)
    print(f"向量化模型 {model_name} 載入成功")
except Exception as e:
    print(f"向量化模型載入失敗: {e}")

class CrawlRequest(BaseModel):
    urls: List[str]
    browser_config: Optional[dict] = None
    crawler_config: Optional[dict] = None
    extraction_strategy: Optional[str] = "json_css"  # json_css 或 llm
    extraction_config: Optional[dict] = None
    enable_caching: Optional[bool] = True
    enable_chunking: Optional[bool] = False
    chunk_size: Optional[int] = 1000
    enable_vectorization: Optional[bool] = False
    enable_rag: Optional[bool] = False
    rag_query: Optional[str] = None

class CrawlResponse(BaseModel):
    success: bool
    data: List[dict]
    error: Optional[str] = None

class ChunkRequest(BaseModel):
    text: str
    chunk_size: int = 1000
    overlap: int = 100

class VectorizeRequest(BaseModel):
    texts: List[str]

class VectorizeResponse(BaseModel):
    embeddings: List[List[float]]

class SearchRequest(BaseModel):
    query: str
    top_k: int = 5

class SearchResponse(BaseModel):
    results: List[Dict[str, Any]]

def get_cache_key(url: str, config: dict) -> str:
    """生成快取鍵"""
    key_str = f"{url}_{json.dumps(config, sort_keys=True)}"
    return hashlib.md5(key_str.encode()).hexdigest()

def get_from_cache(key: str) -> Optional[dict]:
    """從快取中獲取資料"""
    if not redis_client:
        return None
    
    try:
        cached_data = redis_client.get(key)
        if cached_data:
            return json.loads(cached_data)
    except Exception as e:
        print(f"從快取獲取資料時出錯: {e}")
    
    return None

def save_to_cache(key: str, data: dict, expire: int = 3600) -> None:
    """將資料保存到快取"""
    if not redis_client:
        return
    
    try:
        redis_client.setex(key, expire, json.dumps(data))
    except Exception as e:
        print(f"保存資料到快取時出錯: {e}")

def chunk_text(text: str, chunk_size: int, overlap: int) -> List[str]:
    """將文本分塊"""
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        start += chunk_size - overlap
        if start >= len(text):
            break
    return chunks

def vectorize_texts(texts: List[str]) -> List[List[float]]:
    """將文本向量化"""
    if not embedding_model:
        raise HTTPException(status_code=500, detail="向量化模型未初始化")
    
    embeddings = embedding_model.encode(texts)
    return embeddings.tolist()

def search_similar_texts(query: str, texts: List[str], top_k: int = 5) -> List[Dict[str, Any]]:
    """搜尋相似文本"""
    if not embedding_model:
        raise HTTPException(status_code=500, detail="向量化模型未初始化")
    
    # 向量化查詢和文本
    query_embedding = embedding_model.encode([query])
    text_embeddings = embedding_model.encode(texts)
    
    # 計算相似度
    similarities = cosine_similarity(query_embedding, text_embeddings)[0]
    
    # 獲取最相似的文本
    top_indices = np.argsort(similarities)[-top_k:][::-1]
    
    results = []
    for i in top_indices:
        results.append({
            "text": texts[i],
            "similarity": float(similarities[i]),
            "index": int(i)
        })
    
    return results

@app.post("/crawl", response_model=CrawlResponse)
async def crawl_urls(request: CrawlRequest):
    """
    爬取指定的 URLs 並返回結果
    """
    try:
        results = []
        
        # 設定瀏覽器配置
        browser_config = BrowserConfig(**request.browser_config) if request.browser_config else BrowserConfig()
        
        # 設定爬蟲運行配置
        crawler_config = CrawlerRunConfig(**request.crawler_config) if request.crawler_config else CrawlerRunConfig()
        
        # 初始化爬蟲
        async with AsyncWebCrawler(config=browser_config) as crawler:
            for url in request.urls:
                cache_key = None
                cached_result = None
                
                # 檢查快取
                if request.enable_caching:
                    cache_key = get_cache_key(url, request.dict())
                    cached_result = get_from_cache(cache_key)
                
                if cached_result:
                    # 使用快取結果
                    result = cached_result
                    print(f"從快取獲取 {url} 的結果")
                else:
                    # 執行爬取
                    result = await crawler.arun(url=url, config=crawler_config)
                    
                    # 保存到快取
                    if request.enable_caching and cache_key:
                        save_to_cache(cache_key, result)
                        print(f"將 {url} 的結果保存到快取")
                
                # 內容過濾
                # 這裡可以實現 robots.txt 檢查和其他過濾邏輯
                
                # 根據抽取策略處理結果
                if request.extraction_strategy == "llm":
                    # 使用 LLM 抽取策略
                    extraction_strategy = LLMExtractionStrategy(**request.extraction_config) if request.extraction_config else LLMExtractionStrategy()
                    extracted_data = extraction_strategy.extract(result)
                else:
                    # 使用 JsonCss 抽取策略
                    extraction_strategy = JsonCssExtractionStrategy(**request.extraction_config) if request.extraction_config else JsonCssExtractionStrategy()
                    extracted_data = extraction_strategy.extract(result)
                
                # 分塊處理
                chunks = []
                if request.enable_chunking and result.markdown_v2:
                    chunks = chunk_text(result.markdown_v2.get('content', ''), request.chunk_size, request.chunk_size // 10)
                
                # 向量化處理
                embeddings = []
                if request.enable_vectorization and chunks:
                    embeddings = vectorize_texts(chunks)
                
                # RAG 檢索
                rag_results = []
                if request.enable_rag and request.rag_query and chunks:
                    rag_results = search_similar_texts(request.rag_query, chunks, 3)
                
                result_data = {
                    "url": url,
                    "extracted_data": extracted_data,
                    "raw_result": result.dict() if hasattr(result, 'dict') else str(result),
                    "chunks": chunks,
                    "embeddings": embeddings,
                    "rag_results": rag_results
                }
                
                results.append(result_data)
            
            return CrawlResponse(success=True, data=results)
    except Exception as e:
        return CrawlResponse(success=False, data=[], error=str(e))

@app.post("/chunk", response_model=List[str])
async def chunk_text_endpoint(request: ChunkRequest):
    """
    將文本分塊
    """
    try:
        chunks = chunk_text(request.text, request.chunk_size, request.overlap)
        return chunks
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/vectorize", response_model=VectorizeResponse)
async def vectorize_texts_endpoint(request: VectorizeRequest):
    """
    將文本向量化
    """
    try:
        embeddings = vectorize_texts(request.texts)
        return VectorizeResponse(embeddings=embeddings)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/search", response_model=SearchResponse)
async def search_similar_texts_endpoint(request: SearchRequest):
    """
    搜尋相似文本
    """
    # 這裡需要一個文本集合來搜尋，暫時返回空結果
    # 在實際應用中，應該從資料庫或向量存儲中獲取文本集合
    return SearchResponse(results=[])

@app.get("/health")
async def health_check():
    """
    健康檢查端點
    """
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "components": {
            "redis": redis_client is not None,
            "embedding_model": embedding_model is not None
        }
    }

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)