import os

from env_loader import load_env_file


load_env_file()


def _env_int(name, default):
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": _env_int("MYSQL_PORT", 3306),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "xiaomi_store"),
    "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
    "connect_timeout": _env_int("MYSQL_CONNECT_TIMEOUT", 10),
}


POOL_CONFIG = {
    "min_cached": 2,
    "max_cached": 10,
    "max_connections": 30,
    "blocking": True,
    "ping": 1,
}
