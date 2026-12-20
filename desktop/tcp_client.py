from __future__ import annotations

import base64
import hashlib
import json
import queue
import socket
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

from server.tcp.protocol import make_request, recv_frame_sync, send_frame_sync

DEFAULT_SESSION_FILE = Path.home() / ".heli_desktop" / "session.json"
DEFAULT_CACHE_DIR = Path.home() / ".heli_desktop" / "media_cache"


class TcpClientError(Exception):
    """Error raised when a HELI-TCP/1.0 request fails or returns non-ok status."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = int(status)
        self.detail = str(detail)


class HeliTcpClient:
    """Thread-safe persistent HELI-TCP/1.0 Desktop client with auto-ping and reconnect."""

    def __init__(
        self,
        session_file: Optional[Path] = None,
        cache_dir: Optional[Path] = None,
        ping_interval: float = 15.0,
    ) -> None:
        self.session_file = session_file or DEFAULT_SESSION_FILE
        self.cache_dir = cache_dir or DEFAULT_CACHE_DIR
        self.ping_interval = float(ping_interval)

        self.host: str = "127.0.0.1"
        self.port: int = 9000
        self.machine_name: str = socket.gethostname()
        self.token: Optional[str] = None
        self.user: Optional[dict[str, Any]] = None

        self._conn_lock = threading.Lock()
        self._conn_gen: int = 0
        self._sock: Optional[socket.socket] = None
        self._send_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: dict[str, queue.Queue] = {}

        self._event_cb: Optional[Callable[[str, dict[str, Any]], None]] = None
        self._status_cb: Optional[Callable[[str], None]] = None

        self._stop_event = threading.Event()
        self._reader_thread: Optional[threading.Thread] = None
        self._ping_thread: Optional[threading.Thread] = None
        self._reconnect_thread: Optional[threading.Thread] = None
        self._should_reconnect: bool = False
        self._locked_out: bool = False
        self.connected: bool = False
        self.last_latency_ms: Optional[float] = None
        self.p2p_listen_port: int = 0
        self.p2p_local_ip: Optional[str] = None

    def set_p2p_endpoint(self, port: int, local_ip: Optional[str] = None) -> None:
        self.p2p_listen_port = max(0, int(port or 0))
        self.p2p_local_ip = str(local_ip).strip() if local_ip else None

    def build_p2p_payload(self, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        merged = dict(payload or {})
        merged.setdefault("p2pListenPort", int(self.p2p_listen_port))
        if self.p2p_local_ip and "p2pLocalIp" not in merged:
            merged["p2pLocalIp"] = self.p2p_local_ip
        return merged

    def set_event_callback(self, cb: Optional[Callable[[str, dict[str, Any]], None]]) -> None:
        self._event_cb = cb

    def set_status_callback(self, cb: Optional[Callable[[str], None]]) -> None:
        self._status_cb = cb

    def _emit_status(self, status: str) -> None:
        if self._status_cb:
            try:
                self._status_cb(status)
            except Exception:
                pass

    def _emit_event(self, event_name: str, data: dict[str, Any]) -> None:
        if self._event_cb:
            try:
                self._event_cb(event_name, data)
            except Exception:
                pass

    def load_session(self) -> dict[str, Any]:
        if not self.session_file.is_file():
            return {"host": "127.0.0.1", "port": 9000, "token": None, "user": None}
        try:
            data = json.loads(self.session_file.read_text(encoding="utf-8"))
            return {
                "host": str(data.get("host") or "127.0.0.1"),
                "port": int(data.get("port") or 9000),
                "token": data.get("token"),
                "user": data.get("user"),
            }
        except Exception:
            return {"host": "127.0.0.1", "port": 9000, "token": None, "user": None}

    def save_session(self) -> None:
        try:
            self.session_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "host": self.host,
                "port": self.port,
                "token": self.token,
                "user": self.user,
            }
            self.session_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    @staticmethod
    def _close_socket_quiet(sock: Optional[socket.socket]) -> None:
        if sock is None:
            return
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass

    def _fail_all_pending(self, error_msg: str) -> None:
        with self._pending_lock:
            for q in self._pending.values():
                q.put({"type": "res", "ok": False, "status": 503, "error": error_msg})
            self._pending.clear()

    def _teardown_locked(self, stop_reconnect: bool = True, emit_disconnected: bool = True) -> None:
        self._conn_gen += 1
        if stop_reconnect:
            self._should_reconnect = False
            self._stop_event.set()
        self.connected = False
        sock = self._sock
        self._sock = None
        self._close_socket_quiet(sock)
        self._fail_all_pending("Kết nối TCP đã đóng.")
        if emit_disconnected and stop_reconnect:
            self._emit_status("disconnected")

    def _open_socket_and_hello_locked(
        self,
        host: str,
        port: int,
        token: Optional[str],
        timeout: float,
        preserve_reconnect: bool = False,
    ) -> dict[str, Any]:
        self._teardown_locked(stop_reconnect=not preserve_reconnect, emit_disconnected=False)
        self._stop_event.clear()
        self._conn_gen += 1
        gen = self._conn_gen

        sock = socket.create_connection((host, port), timeout=timeout)
        sock.settimeout(None)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._sock = sock
        self.connected = True

        self._reader_thread = threading.Thread(target=self._reader_loop, args=(sock, gen), daemon=True)
        self._reader_thread.start()

        try:
            hello_payload = self.build_p2p_payload({"machineName": self.machine_name, "token": token})
            hello_data = self.request(
                "system.hello",
                hello_payload,
                timeout=timeout,
                skip_token_sync=True,
            )
        except Exception:
            self._teardown_locked(
                stop_reconnect=not preserve_reconnect,
                emit_disconnected=not preserve_reconnect,
            )
            raise

        self._should_reconnect = True
        self._ping_thread = threading.Thread(target=self._ping_loop, args=(gen,), daemon=True)
        self._ping_thread.start()
        return hello_data

    def connect(
        self,
        host: str,
        port: int,
        token: Optional[str] = None,
        machine_name: Optional[str] = None,
        timeout: float = 6.0,
        p2p_listen_port: Optional[int] = None,
        p2p_local_ip: Optional[str] = None,
    ) -> dict[str, Any]:
        with self._conn_lock:
            self.host = str(host).strip()
            self.port = int(port)
            if machine_name:
                self.machine_name = machine_name
            if token is not None:
                self.token = token
            if p2p_listen_port is not None or p2p_local_ip is not None:
                self.set_p2p_endpoint(
                    p2p_listen_port if p2p_listen_port is not None else self.p2p_listen_port,
                    p2p_local_ip if p2p_local_ip is not None else self.p2p_local_ip,
                )
            self._locked_out = False

            hello_data = self._open_socket_and_hello_locked(
                self.host,
                self.port,
                self.token,
                timeout,
                preserve_reconnect=False,
            )
            if hello_data.get("resumed") and hello_data.get("user"):
                self.user = hello_data["user"]
            self._emit_status("connected")
            self.save_session()
            return hello_data

    def disconnect(self, stop_reconnect: bool = True) -> None:
        with self._conn_lock:
            self._teardown_locked(stop_reconnect=stop_reconnect, emit_disconnected=True)

    def request(
        self,
        action: str,
        payload: Optional[dict[str, Any]] = None,
        timeout: float = 15.0,
        skip_token_sync: bool = False,
    ) -> dict[str, Any]:
        sock = self._sock
        if not self.connected or sock is None:
            raise TcpClientError(503, "Chưa kết nối tới máy chủ TCP.")

        req_id = str(uuid.uuid4())
        envelope = make_request(action, payload or {}, token=self.token, req_id=req_id)
        resp_q: queue.Queue = queue.Queue(maxsize=1)
        with self._pending_lock:
            self._pending[req_id] = resp_q

        try:
            t0 = time.perf_counter()
            send_frame_sync(sock, envelope, lock=self._send_lock)
            resp = resp_q.get(timeout=timeout)
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000, 1)
        except queue.Empty as exc:
            raise TcpClientError(504, f"Hết thời gian chờ phản hồi từ Server cho lệnh '{action}'.") from exc
        except OSError as exc:
            raise TcpClientError(503, f"Lỗi đường truyền TCP: {exc}") from exc
        finally:
            with self._pending_lock:
                self._pending.pop(req_id, None)

        if not resp.get("ok"):
            status = int(resp.get("status") or 500)
            detail = str(resp.get("error") or "Yêu cầu thất bại.")
            if status in (401, 403) and action == "system.hello":
                self.token = None
                self.user = None
                self.save_session()
            raise TcpClientError(status, detail)

        data = resp.get("data") or {}
        if not skip_token_sync:
            if action in ("auth.login", "auth.register", "auth.anonymous_session", "auth.recover"):
                self.token = data.get("token")
                self.user = data
                self.save_session()
            elif action in ("auth.logout", "user.account.delete"):
                self.token = None
                self.user = None
                self.save_session()
            elif action == "user.profile.update" and data.get("user"):
                self.user = data["user"]
                self.save_session()
        return data

    def ping_now(self) -> float:
        t0 = time.perf_counter()
        self.request("system.ping", timeout=5.0)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        self.last_latency_ms = ms
        return ms

    def fetch_media_bytes(self, asset_path: str) -> Optional[bytes]:
        clean = str(asset_path or "").split("?", 1)[0].strip()
        if not clean:
            return None
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(clean.encode("utf-8")).hexdigest()[:16]
        ext = Path(clean).suffix.lower() or ".bin"
        cache_file = self.cache_dir / f"{digest}{ext}"
        if cache_file.is_file():
            return cache_file.read_bytes()

        if not self.connected:
            return None
        try:
            res = self.request("media.fetch", {"path": clean}, timeout=15.0)
            raw = base64.b64decode(res.get("data_b64") or "")
            if raw:
                cache_file.write_bytes(raw)
                return raw
        except Exception:
            return None
        return None

    def _reader_loop(self, sock: socket.socket, gen: int) -> None:
        try:
            while not self._stop_event.is_set() and self._conn_gen == gen:
                frame = recv_frame_sync(sock)
                if frame is None:
                    break
                ftype = frame.get("type")
                if ftype == "res":
                    req_id = frame.get("id")
                    with self._pending_lock:
                        q = self._pending.get(req_id)
                    if q is not None:
                        q.put(frame)
                elif ftype == "event":
                    ename = str(frame.get("event") or "")
                    edata = frame.get("data") or {}
                    if ename == "server.force_disconnect":
                        if edata.get("locked"):
                            self._locked_out = True
                            self._should_reconnect = False
                            self.token = None
                            self.user = None
                            self.save_session()
                        else:
                            self._should_reconnect = False
                    elif ename == "server.shutting_down":
                        if not self._locked_out:
                            self._should_reconnect = True
                    self._emit_event(ename, edata)
        except Exception:
            pass
        finally:
            if self._conn_gen == gen:
                self.connected = False
                if self._sock is sock:
                    self._sock = None
                self._close_socket_quiet(sock)
                self._fail_all_pending("Mất kết nối TCP tới máy chủ.")
                if self._should_reconnect and not self._locked_out and not self._stop_event.is_set():
                    self._emit_status("reconnecting")
                    self._start_reconnect_loop()
                else:
                    self._emit_status("disconnected")

    def _ping_loop(self, gen: int) -> None:
        while self._conn_gen == gen and not self._stop_event.wait(self.ping_interval):
            if not self.connected or self._conn_gen != gen:
                break
            try:
                self.ping_now()
            except Exception:
                pass

    def _start_reconnect_loop(self) -> None:
        if self._reconnect_thread and self._reconnect_thread.is_alive():
            return
        self._reconnect_thread = threading.Thread(target=self._reconnect_loop, daemon=True)
        self._reconnect_thread.start()

    def _reconnect_loop(self) -> None:
        delay = 1.0
        while self._should_reconnect and not self._locked_out and not self._stop_event.is_set():
            if self._stop_event.wait(delay):
                break
            if not self._should_reconnect or self._locked_out or self._stop_event.is_set():
                break
            try:
                with self._conn_lock:
                    if self.connected or not self._should_reconnect or self._locked_out or self._stop_event.is_set():
                        return
                    hello_data = self._open_socket_and_hello_locked(
                        self.host,
                        self.port,
                        self.token,
                        timeout=5.0,
                        preserve_reconnect=True,
                    )
                    if hello_data.get("resumed") and hello_data.get("user"):
                        self.user = hello_data["user"]
                    self._emit_status("connected")
                    self._emit_event("client.reconnected", hello_data)
                    return
            except TcpClientError as te:
                if te.status == 403:
                    self._locked_out = True
                    self._should_reconnect = False
                    self.token = None
                    self.user = None
                    self.save_session()
                    self._emit_status("disconnected")
                    self._emit_event("server.force_disconnect", {"reason": te.detail, "locked": True})
                    return
            except Exception:
                pass
            delay = min(15.0, delay * 2.0)
