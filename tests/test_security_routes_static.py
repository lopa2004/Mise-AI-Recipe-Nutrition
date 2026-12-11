import ast
from pathlib import Path

MAIN = Path(__file__).parents[1] / "app" / "main.py"
TREE = ast.parse(MAIN.read_text(encoding="utf-8"))

def route_functions():
    found = []
    for node in TREE.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dec in node.decorator_list:
            if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and isinstance(dec.func.value, ast.Name) and dec.func.value.id == "app" and dec.func.attr in {"get", "post", "put", "patch", "delete"}:
                found.append((dec.args[0].value, node))
    return found

def test_all_non_public_api_routes_require_authentication():
    public = {"/", "/api/auth/register", "/api/auth/login", "/api/auth/refresh", "/api/auth/recover"}
    missing = []
    for path, fn in route_functions():
        if path.startswith("/api/") and path not in public:
            source = ast.unparse(fn.args)
            if "Depends(auth_user)" not in source:
                missing.append((path, fn.name))
    assert not missing, f"API routes without auth_user dependency: {missing}"

def test_logout_and_password_change_are_authenticated():
    routes = {path: fn for path, fn in route_functions()}
    for path in ("/api/auth/logout", "/api/account/change-password"):
        assert path in routes
        assert "Depends(auth_user)" in ast.unparse(routes[path].args)

def test_refresh_sessions_are_persisted_and_token_version_is_checked():
    source = MAIN.read_text(encoding="utf-8")
    assert "RefreshSession" in source
    assert "token_version" in source
    assert "hash_refresh_token" in source

def test_security_headers_and_request_limits_are_configured():
    source = MAIN.read_text(encoding="utf-8")
    for header in ("X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy", "Content-Security-Policy"):
        assert header in source
    assert "MAX_REQUEST_BYTES" in source


def test_password_recovery_and_account_deletion_are_present():
    source = MAIN.read_text(encoding="utf-8")
    assert '"/api/auth/recover"' in source
    assert "recovery_code_hash" in source
    assert "compare_digest" in source
    assert '"/api/account"' in source
    assert "confirmation" in source and "DELETE" in source
