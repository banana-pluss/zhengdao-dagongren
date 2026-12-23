"""Deployment settings. Sensitive values are provided by systemd."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_SOCKET = os.getenv("DB_SOCKET") or None
DB_USER = os.environ["DB_USER"]
DB_PASSWORD = os.environ["DB_PASSWORD"]
DB_NAME = os.environ["DB_NAME"]
DB_CHARSET = "utf8mb4"
PBKDF2_ITER = 600_000
SESSION_KEY = bytes.fromhex(os.environ["SESSION_KEY"])
if len(SESSION_KEY) < 32 or not DB_PASSWORD:
    raise RuntimeError("Incomplete server environment")
# 本地测试账号：精力无限（上线前务必清空，勿把测试名单提交到生产）
TEST_ACCOUNTS = frozenset({"mmm", "mmmm"})
TEST_ENERGY = 999999999
