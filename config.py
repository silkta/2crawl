import os
from typing import Optional, Dict, Any

class Config:
    # 伺服器配置
    HOST = os.environ.get("HOST", "0.0.0.0")
    PORT = int(os.environ.get("PORT", 8000))
    
    # 瀏覽器配置
    BROWSER_CONFIG = {
        "headless": True,
        "browser_type": "chromium",
        "proxy": os.environ.get("PROXY", None),
        "user_agent": os.environ.get("USER_AGENT", None),
        "timeout": int(os.environ.get("BROWSER_TIMEOUT", 30)),
    }
    
    # 爬蟲運行配置
    CRAWLER_CONFIG = {
        "wait_for": os.environ.get("WAIT_FOR", None),
        "timeout": int(os.environ.get("CRAWLER_TIMEOUT", 60)),
        "page_timeout": int(os.environ.get("PAGE_TIMEOUT", 30)),
        "delay_before_return_html": float(os.environ.get("DELAY_BEFORE_RETURN_HTML", 0.5)),
    }
    
    # 抽取策略配置
    EXTRACTION_CONFIG = {
        "json_css": {
            "schema": {},
            "instructions": ""
        },
        "llm": {
            "provider": os.environ.get("LLM_PROVIDER", "openai"),
            "model": os.environ.get("LLM_MODEL", "gpt-3.5-turbo"),
            "api_key": os.environ.get("LLM_API_KEY", None),
            "instruction": ""
        }
    }
    
    # 向量資料庫配置
    VECTOR_DB_CONFIG = {
        "provider": os.environ.get("VECTOR_DB_PROVIDER", "milvus"),
        "host": os.environ.get("VECTOR_DB_HOST", "localhost"),
        "port": int(os.environ.get("VECTOR_DB_PORT", 19530)),
        "username": os.environ.get("VECTOR_DB_USERNAME", None),
        "password": os.environ.get("VECTOR_DB_PASSWORD", None),
        "api_key": os.environ.get("VECTOR_DB_API_KEY", None),
    }
    
    # 快取配置
    CACHE_CONFIG = {
        "provider": os.environ.get("CACHE_PROVIDER", "redis"),
        "host": os.environ.get("CACHE_HOST", "localhost"),
        "port": int(os.environ.get("CACHE_PORT", 6379)),
        "db": int(os.environ.get("CACHE_DB", 0)),
        "password": os.environ.get("CACHE_PASSWORD", None),
    }
    
    # 代理配置
    PROXY_CONFIG = {
        "http": os.environ.get("HTTP_PROXY", None),
        "https": os.environ.get("HTTPS_PROXY", None),
    }
    
    # 其他進階配置
    ADVANCED_CONFIG = {
        "screenshot": bool(os.environ.get("SCREENSHOT", False)),
        "pdf": bool(os.environ.get("PDF", False)),
        "session": bool(os.environ.get("SESSION", False)),
        "ssl_verification": bool(os.environ.get("SSL_VERIFICATION", True)),
    }

# 載入環境變數的輔助函數
def load_config_from_env() -> Dict[str, Any]:
    """
    從環境變數載入配置
    """
    config = {}
    
    # 伺服器配置
    config["HOST"] = os.environ.get("HOST", Config.HOST)
    config["PORT"] = int(os.environ.get("PORT", Config.PORT))
    
    # 瀏覽器配置
    config["BROWSER_CONFIG"] = {
        "headless": bool(os.environ.get("BROWSER_HEADLESS", Config.BROWSER_CONFIG["headless"])),
        "browser_type": os.environ.get("BROWSER_TYPE", Config.BROWSER_CONFIG["browser_type"]),
        "proxy": os.environ.get("PROXY", Config.BROWSER_CONFIG["proxy"]),
        "user_agent": os.environ.get("USER_AGENT", Config.BROWSER_CONFIG["user_agent"]),
        "timeout": int(os.environ.get("BROWSER_TIMEOUT", Config.BROWSER_CONFIG["timeout"])),
    }
    
    # 爬蟲運行配置
    config["CRAWLER_CONFIG"] = {
        "wait_for": os.environ.get("WAIT_FOR", Config.CRAWLER_CONFIG["wait_for"]),
        "timeout": int(os.environ.get("CRAWLER_TIMEOUT", Config.CRAWLER_CONFIG["timeout"])),
        "page_timeout": int(os.environ.get("PAGE_TIMEOUT", Config.CRAWLER_CONFIG["page_timeout"])),
        "delay_before_return_html": float(os.environ.get("DELAY_BEFORE_RETURN_HTML", Config.CRAWLER_CONFIG["delay_before_return_html"])),
    }
    
    # 其他配置可以依此類推...
    
    return config