"""pytest 共享配置：确保 backend/ 可导入，并使用独立测试数据库（不污染开发库）。"""

import os
import sys
from pathlib import Path

# 环境变量优先级高于 .env，使整个测试会话使用 test_app.db
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_app.db")

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
