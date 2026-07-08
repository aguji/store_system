import pymysql

from config import DB_CONFIG


class DatabaseConnectionError(RuntimeError):
    """Raised when MySQL cannot be reached with the current local config."""

    def __init__(self, message, *, code="DB_CONNECTION_FAILED", details=None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def _connection_error_message(exc, cfg):
    errno = exc.args[0] if getattr(exc, "args", None) else None
    database = cfg.get("database")
    host = cfg.get("host")
    port = cfg.get("port")
    user = cfg.get("user")

    if errno == 1045:
        return (
            "数据库连接失败：账号或密码错误。请检查 .env 中的 "
            "MYSQL_USER 和 MYSQL_PASSWORD。"
        )
    if errno == 1049:
        return (
            f"数据库连接失败：数据库 `{database}` 不存在或名称写错。"
            "请检查 .env 中的 MYSQL_DATABASE。"
        )
    if errno in (2002, 2003, 2005):
        return (
            f"数据库连接失败：无法连接到 MySQL 服务 {host}:{port}。"
            "请确认 MySQL 已启动，端口和主机配置正确。"
        )
    if errno == 1044:
        return (
            f"数据库连接失败：用户 `{user}` 没有访问数据库 `{database}` 的权限。"
            "请检查 MySQL 授权。"
        )
    return (
        f"数据库连接失败：无法连接到 `{database}` ({host}:{port})。"
        "请检查 .env 中的数据库地址、账号、密码和数据库名称。"
    )


def get_connection(*, dict_cursor=True, autocommit=False):
    """Create a MySQL connection from shared config without exposing secrets."""
    cfg = dict(DB_CONFIG)
    cfg["autocommit"] = autocommit
    if dict_cursor:
        cfg["cursorclass"] = pymysql.cursors.DictCursor
    try:
        return pymysql.connect(**cfg)
    except pymysql.MySQLError as exc:
        raise DatabaseConnectionError(
            _connection_error_message(exc, cfg),
            details={
                "mysql_error": exc.__class__.__name__,
                "mysql_errno": exc.args[0] if getattr(exc, "args", None) else None,
                "database": cfg.get("database"),
                "host": cfg.get("host"),
                "port": cfg.get("port"),
                "user": cfg.get("user"),
            },
        ) from exc
