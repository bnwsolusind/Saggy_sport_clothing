"""Aturan hak akses terpusat untuk peran Admin dan Owner."""


class AuthorizationError(PermissionError):
    """Aksi tidak diizinkan untuk peran pengguna saat ini."""


ADMIN_ONLY = frozenset(
    {
        "create_product",
        "update_product",
        "delete_product",
        "create_sale",
        "update_sale",
        "delete_sale",
        "import_sales",
        "run_regression",
        "create_prediction",
        "update_prediction",
        "delete_prediction",
        "manage_users",
    }
)
READ_ACTIONS = frozenset(
    {
        "view_dashboard",
        "view_products",
        "view_sales",
        "view_trends",
        "view_regression",
        "view_predictions",
        "view_reports",
        "download_reports",
    }
)
OWNER_READ_ACTIONS = frozenset({"view_dashboard", "view_reports", "download_reports"})


def is_allowed(role: str | None, action: str) -> bool:
    if role == "admin":
        return action in READ_ACTIONS or action in ADMIN_ONLY
    if role == "owner":
        return action in OWNER_READ_ACTIONS
    return False


def require_permission(role: str | None, action: str) -> None:
    if not is_allowed(role, action):
        raise AuthorizationError(f"Akses ditolak untuk aksi: {action}.")
