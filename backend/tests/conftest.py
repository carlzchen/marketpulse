"""pytest 共享配置：确保 backend/ 可导入，并使用独立测试数据库（每次运行全新）。"""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

# 环境变量优先级高于 .env，使整个测试会话使用 test_app.db
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_app.db")
# 测试强制使用 akshare（避免本地 .env 的 DATA_PROVIDER=tencent 污染测试工厂断言）
os.environ["DATA_PROVIDER"] = "akshare"

# 清理上次运行残留的测试库，保证用例从干净状态开始
for suffix in ("", "-wal", "-shm"):
    db_file = BACKEND_DIR / f"test_app.db{suffix}"
    if db_file.exists():
        db_file.unlink()

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
