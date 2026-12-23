"""数据库访问层：轻量连接管理 + 事务上下文。

连接参数来自 config.py。所有写操作走事务，异常自动回滚。
"""
from contextlib import contextmanager
import pymysql
import pymysql.cursors

import config


def connect():
    return pymysql.connect(
        unix_socket=config.DB_SOCKET,
        connect_timeout=4,
        read_timeout=10,
        write_timeout=10,
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset=config.DB_CHARSET,
        collation="utf8mb4_unicode_ci",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


@contextmanager
def tx():
    """事务上下文：with db.tx() as cur: ... 正常提交，异常回滚。"""
    conn = connect()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def query():
    """只读上下文。"""
    conn = connect()
    try:
        with conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def one(sql, args=None):
    with query() as cur:
        cur.execute(sql, args or ())
        return cur.fetchone()


def many(sql, args=None):
    with query() as cur:
        cur.execute(sql, args or ())
        return cur.fetchall()


def fetch_all(sql, args=None):
    return many(sql, args)
