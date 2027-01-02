"""Direct Canva Connect REST API v1 Client (OAuth 2.0 + PKCE S256) & Canva MCP Helper.

Uses Python standard library (`urllib.request`, `http.server`, `hashlib`, `base64`, `secrets`)
so zero extra network dependencies are needed on macOS, Windows, or Linux.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

from google_flow_image.db import PfsDatabase

DEFAULT_CANVA_CALLBACK_PORT = 8787
DEFAULT_CANVA_REDIRECT_URI = f"http://127.0.0.1:{DEFAULT_CANVA_CALLBACK_PORT}/oauth/canva/callback"
CANVA_AUTH_URL = "https://www.canva.com/api/oauth/authorize"
CANVA_TOKEN_URL = "https://api.canva.com/rest/v1/oauth/token"
CANVA_API_BASE = "https://api.canva.com/rest/v1"
CANVA_SCOPES = "asset:read asset:write design:content:read design:content:write design:meta:read profile:read"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"

_SETTINGS_KEY = "canva_connect"


def generate_pkce_pair() -> tuple[str, str]:
    """Return RFC 7636 PKCE `(code_verifier, code_challenge)` using `S256`."""
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _b64_utf8_name(name: str, max_chars: int = 50) -> str:
    trimmed = (name or "PFS Design").strip()[:max_chars]
    return base64.b64encode(trimmed.encode("utf-8")).decode("ascii")


def _mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "••••"
    return f"{s[:4]}••••{s[-4:]}"


def get_canva_mcp_config() -> dict[str, Any]:
    """Return ready-to-copy MCP configuration snippet for official Canva MCP (`mcp.canva.com/mcp`)."""
    return {
        "mcpServers": {
            "canva": {
                "command": "npx",
                "args": ["-y", "mcp-remote", "https://mcp.canva.com/mcp"],
            }
        }
    }


def _http_json_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Canva API HTTP {exc.code}: {err_body}") from exc


class CanvaConnectManager:
    """Persistent Canva Connect OAuth 2.0 + PKCE manager backed by SQLite `pfs.db`."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir.resolve()
        self.db = PfsDatabase.for_dir(self.output_dir)
        self._lock = threading.Lock()
        self._pending_oauth: dict[str, dict[str, Any]] = {}
        self._callback_server: HTTPServer | None = None

    def _load_state(self) -> dict[str, Any]:
        raw = self.db.get_setting(_SETTINGS_KEY, {})
        return raw if isinstance(raw, dict) else {}

    def _save_state(self, state: dict[str, Any]) -> None:
        self.db.set_setting(_SETTINGS_KEY, state)

    def get_public_status(self) -> dict[str, Any]:
        st = self._load_state()
        client_id = str(st.get("client_id") or "")
        client_secret = str(st.get("client_secret") or "")
        access_token = str(st.get("access_token") or "")
        expires_at = float(st.get("expires_at") or 0.0)
        connected = bool(access_token) and (expires_at > time.time() or bool(st.get("refresh_token")))
        return {
            "configured": bool(client_id and client_secret),
            "connected": connected,
            "client_id_masked": _mask_secret(client_id),
            "client_id": client_id,
            "has_secret": bool(client_secret),
            "redirect_uri": str(st.get("redirect_uri") or DEFAULT_CANVA_REDIRECT_URI),
            "scopes": CANVA_SCOPES,
            "user_display_name": str(st.get("user_display_name") or ""),
            "expires_at": int(expires_at) if expires_at else 0,
            "recent_syncs": self.db.list_canva_sync_entries(limit=12),
            "mcp_config": get_canva_mcp_config(),
        }

    def save_credentials(
        self,
        *,
        client_id: str,
        client_secret: str = "",
        redirect_uri: str | None = None,
    ) -> dict[str, Any]:
        st = self._load_state()
        cid = client_id.strip()
        if not cid:
            raise ValueError("Vui lòng nhập Canva Client ID.")
        st["client_id"] = cid
        if client_secret.strip():
            st["client_secret"] = client_secret.strip()
        st["redirect_uri"] = (redirect_uri or st.get("redirect_uri") or DEFAULT_CANVA_REDIRECT_URI).strip()
        self._save_state(st)
        return self.get_public_status()

    def disconnect(self) -> dict[str, Any]:
        st = self._load_state()
        for k in ("access_token", "refresh_token", "expires_at", "user_display_name"):
            st.pop(k, None)
        self._save_state(st)
        return self.get_public_status()

    def _start_local_callback_listener(self, port: int = DEFAULT_CANVA_CALLBACK_PORT) -> bool:
        manager = self
        with self._lock:
            if self._callback_server is not None:
                return True

            class _Handler(BaseHTTPRequestHandler):
                def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                    return

                def do_GET(self) -> None:  # noqa: N802
                    parsed = urllib.parse.urlparse(self.path)
                    if parsed.path != "/oauth/canva/callback":
                        self.send_response(404)
                        self.end_headers()
                        return
                    qs = urllib.parse.parse_qs(parsed.query)
                    code = (qs.get("code") or [""])[0]
                    state = (qs.get("state") or [""])[0]
                    err = (qs.get("error") or [""])[0]
                    if err:
                        html_msg = f"<h2>Không thể kết nối Canva</h2><p>{err}</p>"
                        status = 400
                    else:
                        try:
                            manager.complete_oauth_callback(code=code, state=state)
                            html_msg = "<h2>Đã kết nối Canva thành công!</h2><p>Bạn có thể đóng tab này và quay lại ứng dụng PFS.</p>"
                            status = 200
                        except Exception as exc:
                            html_msg = f"<h2>Lỗi xác thực Canva</h2><p>{exc}</p>"
                            status = 400
                    body = (
                        "<!DOCTYPE html><html lang='vi'><head><meta charset='utf-8'/>"
                        "<style>body{font-family:-apple-system,sans-serif;background:#131314;color:#e3e3e3;"
                        "display:grid;place-items:center;height:100vh;margin:0;text-align:center;}</style>"
                        f"</head><body><div>{html_msg}</div></body></html>"
                    ).encode("utf-8")
                    self.send_response(status)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            try:
                server = HTTPServer(("127.0.0.1", port), _Handler)
            except OSError:
                return False

            self._callback_server = server

            def _serve() -> None:
                server.timeout = 180.0
                try:
                    server.handle_request()
                finally:
                    try:
                        server.server_close()
                    except Exception:
                        pass
                    with manager._lock:
                        if manager._callback_server is server:
                            manager._callback_server = None

            t = threading.Thread(target=_serve, name="pfs-canva-oauth-cb", daemon=True)
            t.start()
            return True

    def start_oauth_flow(self, *, open_browser: bool = True) -> dict[str, Any]:
        st = self._load_state()
        client_id = str(st.get("client_id") or "").strip()
        client_secret = str(st.get("client_secret") or "").strip()
        if not client_id or not client_secret:
            raise ValueError("Hãy nhập Client ID và Client Secret từ Canva Developer Portal trước.")
        redirect_uri = str(st.get("redirect_uri") or DEFAULT_CANVA_REDIRECT_URI).strip()
        verifier, challenge = generate_pkce_pair()
        state_tok = secrets.token_urlsafe(24)

        with self._lock:
            self._pending_oauth[state_tok] = {
                "verifier": verifier,
                "redirect_uri": redirect_uri,
                "created_at": time.time(),
            }
            # Prune stale states > 15 min
            cutoff = time.time() - 900.0
            self._pending_oauth = {k: v for k, v in self._pending_oauth.items() if v["created_at"] >= cutoff}

        parsed = urllib.parse.urlparse(redirect_uri)
        listener_started = False
        if parsed.hostname in ("127.0.0.1", "localhost") and parsed.port == DEFAULT_CANVA_CALLBACK_PORT:
            listener_started = self._start_local_callback_listener(DEFAULT_CANVA_CALLBACK_PORT)

        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "scope": CANVA_SCOPES,
            "state": state_tok,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        auth_url = f"{CANVA_AUTH_URL}?{urllib.parse.urlencode(params)}"
        if open_browser:
            try:
                webbrowser.open(auth_url)
            except Exception:
                pass
        return {
            "auth_url": auth_url,
            "state": state_tok,
            "code_challenge": challenge,
            "redirect_uri": redirect_uri,
            "listener_started": listener_started,
        }

    def _basic_auth_header(self, client_id: str, client_secret: str) -> str:
        raw = f"{client_id}:{client_secret}".encode("utf-8")
        return "Basic " + base64.b64encode(raw).decode("ascii")

    def complete_oauth_callback(self, *, code: str, state: str) -> dict[str, Any]:
        if not code or not state:
            raise ValueError("Thiếu mã code hoặc state OAuth.")
        with self._lock:
            pending = self._pending_oauth.pop(state, None)
        if pending is None:
            raise ValueError("Phiên OAuth không hợp lệ hoặc đã hết hạn.")

        st = self._load_state()
        client_id = str(st.get("client_id") or "")
        client_secret = str(st.get("client_secret") or "")
        if not client_id or not client_secret:
            raise ValueError("Thiếu thông tin Canva Client ID / Secret.")

        form = urllib.parse.urlencode(
            {
                "grant_type": "authorization_code",
                "code": code,
                "code_verifier": pending["verifier"],
                "redirect_uri": pending["redirect_uri"],
            }
        ).encode("utf-8")
        tok = _http_json_request(
            "POST",
            CANVA_TOKEN_URL,
            headers={
                "Authorization": self._basic_auth_header(client_id, client_secret),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=form,
        )
        st["access_token"] = str(tok.get("access_token") or "")
        if tok.get("refresh_token"):
            st["refresh_token"] = str(tok.get("refresh_token"))
        expires_in = float(tok.get("expires_in") or 3600.0)
        st["expires_at"] = time.time() + expires_in

        # Fetch user profile display name if scope granted (non-fatal)
        try:
            prof = _http_json_request(
                "GET",
                f"{CANVA_API_BASE}/users/me/profile",
                headers={"Authorization": f"Bearer {st['access_token']}"},
                timeout=12.0,
            )
            st["user_display_name"] = str((prof.get("profile") or {}).get("display_name") or "")
        except Exception:
            pass

        self._save_state(st)
        return self.get_public_status()

    def get_valid_access_token(self) -> str:
        st = self._load_state()
        access_token = str(st.get("access_token") or "")
        refresh_token = str(st.get("refresh_token") or "")
        expires_at = float(st.get("expires_at") or 0.0)

        if access_token and expires_at > time.time() + 300.0:
            return access_token

        if not refresh_token:
            raise ValueError("Chưa kết nối tài khoản Canva. Hãy bấm 'Kết nối Canva' trong Cài đặt.")

        client_id = str(st.get("client_id") or "")
        client_secret = str(st.get("client_secret") or "")
        form = urllib.parse.urlencode(
            {
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
            }
        ).encode("utf-8")
        tok = _http_json_request(
            "POST",
            CANVA_TOKEN_URL,
            headers={
                "Authorization": self._basic_auth_header(client_id, client_secret),
                "Content-Type": "application/x-www-form-urlencoded",
            },
            body=form,
        )
        st["access_token"] = str(tok.get("access_token") or "")
        if tok.get("refresh_token"):
            st["refresh_token"] = str(tok.get("refresh_token"))
        st["expires_at"] = time.time() + float(tok.get("expires_in") or 3600.0)
        self._save_state(st)
        return st["access_token"]

    def upload_asset(
        self,
        file_path: Path,
        name: str,
        *,
        local_kind: str = "layer",
        local_id: str = "",
        max_polls: int = 15,
        poll_interval: float = 0.8,
    ) -> dict[str, Any]:
        """Upload a PNG/JPG/SVG asset into Canva Uploads library via `/v1/asset-uploads`."""
        if not file_path.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp để đẩy lên Canva: {file_path}")
        token = self.get_valid_access_token()
        meta = json.dumps({"name_base64": _b64_utf8_name(name)}, separators=(",", ":"))
        payload = file_path.read_bytes()
        created = _http_json_request(
            "POST",
            f"{CANVA_API_BASE}/asset-uploads",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/octet-stream",
                "Asset-Upload-Metadata": meta,
            },
            body=payload,
            timeout=60.0,
        )
        job = created.get("job") or created
        job_id = str(job.get("id") or "")
        status = str(job.get("status") or "")
        for _ in range(max_polls):
            if status in ("success", "failed"):
                break
            time.sleep(poll_interval)
            polled = _http_json_request(
                "GET",
                f"{CANVA_API_BASE}/asset-uploads/{urllib.parse.quote(job_id)}",
                headers={"Authorization": f"Bearer {token}"},
            )
            job = polled.get("job") or polled
            status = str(job.get("status") or "")

        if status != "success":
            err = (job.get("error") or {}).get("message") or f"Asset upload status: {status}"
            raise RuntimeError(f"Đẩy tài nguyên lên Canva thất bại: {err}")

        asset = job.get("asset") or {}
        asset_id = str(asset.get("id") or "")
        entry = self.db.add_canva_sync_entry(
            {
                "id": f"cv-{uuid.uuid4().hex[:8]}",
                "local_kind": local_kind,
                "local_id": local_id,
                "canva_type": "asset",
                "canva_id": asset_id,
                "title": name,
            }
        )
        return {"status": "ok", "asset_id": asset_id, "asset": asset, "log": entry}

    def import_pptx_design(
        self,
        pptx_path: Path,
        title: str,
        *,
        local_kind: str = "svg",
        local_id: str = "",
        max_polls: int = 20,
        poll_interval: float = 0.8,
    ) -> dict[str, Any]:
        """Push a native multi-layer `.pptx` directly to Canva `/v1/imports` and return its live `edit_url`."""
        if not pptx_path.exists():
            raise FileNotFoundError(f"Không tìm thấy tệp .pptx để đẩy lên Canva: {pptx_path}")
        token = self.get_valid_access_token()
        meta = json.dumps(
            {"title_base64": _b64_utf8_name(title), "mime_type": PPTX_MIME},
            separators=(",", ":"),
        )
        payload = pptx_path.read_bytes()
        created = _http_json_request(
            "POST",
            f"{CANVA_API_BASE}/imports",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/octet-stream",
                "Import-Metadata": meta,
            },
            body=payload,
            timeout=90.0,
        )
        job = created.get("job") or created
        job_id = str(job.get("id") or "")
        status = str(job.get("status") or "")
        for _ in range(max_polls):
            if status in ("success", "failed"):
                break
            time.sleep(poll_interval)
            polled = _http_json_request(
                "GET",
                f"{CANVA_API_BASE}/imports/{urllib.parse.quote(job_id)}",
                headers={"Authorization": f"Bearer {token}"},
            )
            job = polled.get("job") or polled
            status = str(job.get("status") or "")

        if status != "success":
            err = (job.get("error") or {}).get("message") or f"Import status: {status}"
            raise RuntimeError(f"Đẩy thiết kế sang Canva thất bại: {err}")

        designs = (job.get("result") or {}).get("designs") or []
        design = designs[0] if designs else {}
        urls = design.get("urls") or {}
        edit_url = str(urls.get("edit_url") or "")
        view_url = str(urls.get("view_url") or "")
        design_id = str(design.get("id") or "")

        entry = self.db.add_canva_sync_entry(
            {
                "id": f"cv-{uuid.uuid4().hex[:8]}",
                "local_kind": local_kind,
                "local_id": local_id,
                "canva_type": "design",
                "canva_id": design_id,
                "title": title,
                "edit_url": edit_url,
                "view_url": view_url,
            }
        )
        return {
            "status": "ok",
            "design_id": design_id,
            "edit_url": edit_url,
            "view_url": view_url,
            "design": design,
            "log": entry,
        }
