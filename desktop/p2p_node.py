from __future__ import annotations

import hashlib
import hmac
import secrets
import socket
import threading
import time
import uuid
from typing import Any, Callable, Optional

from server.tcp.protocol import ProtocolError, recv_frame_sync, send_frame_sync


def detect_local_lan_ip() -> Optional[str]:
    """Best-effort detection of a non-loopback local LAN IPv4 address."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.2)
            sock.connect(("8.8.8.8", 80))
            ip = sock.getsockname()[0]
            if ip and not ip.startswith("127.") and ip != "0.0.0.0":
                return ip
    except OSError:
        pass

    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip != "0.0.0.0":
                return ip
    except OSError:
        pass

    return None


def _compute_hmac_sig(p2p_secret: str, room_id: str, nonce: str) -> str:
    return hmac.new(
        p2p_secret.encode("utf-8"),
        f"{room_id}:{nonce}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


class HeliPeerNode:
    """Pure TCP Peer-to-Peer node using HELI-TCP/1.0 framing and HMAC-SHA256 mutual auth."""

    HANDSHAKE_TIMEOUT_S = 2.5

    def __init__(
        self,
        on_message: Optional[Callable[[str, dict[str, Any]], None]] = None,
        on_typing: Optional[Callable[[str, bool, str], None]] = None,
        on_peer_left: Optional[Callable[[str, str], None]] = None,
        on_status_change: Optional[Callable[[str, str, str], None]] = None,
        bind_host: str = "0.0.0.0",
        bind_port: int = 0,
    ) -> None:
        self._on_message = on_message
        self._on_typing = on_typing
        self._on_peer_left = on_peer_left
        self._on_status_change = on_status_change
        self._bind_host = str(bind_host or "0.0.0.0")
        self._bind_port = int(bind_port or 0)

        self._state_lock = threading.Lock()
        self._status_lock = threading.RLock()
        self._send_lock = threading.Lock()
        self._stop_event = threading.Event()

        self._server_sock: Optional[socket.socket] = None
        self._listen_port: int = 0
        self._accept_thread: Optional[threading.Thread] = None
        self._reader_thread: Optional[threading.Thread] = None
        self._inbound_threads: set[threading.Thread] = set()

        # {room_id: (p2p_secret, expires_at_monotonic)}
        self._pending_sessions: dict[str, tuple[str, float]] = {}

        self._conn_gen: int = 0
        self._active_room_id: Optional[str] = None
        self._active_sock: Optional[socket.socket] = None
        self._remote_endpoint: Optional[str] = None
        self._left_emitted_rooms: set[str] = set()
        self._locally_closed_rooms: set[str] = set()

    @property
    def listen_port(self) -> int:
        with self._state_lock:
            return self._listen_port

    @staticmethod
    def _close_socket_quiet(sock: Optional[socket.socket]) -> None:
        if sock is None:
            return
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass

    @staticmethod
    def _join_thread_quiet(thread: Optional[threading.Thread], timeout: float = 2.0) -> None:
        if thread is None or thread is threading.current_thread():
            return
        try:
            thread.join(timeout=timeout)
        except Exception:
            pass

    def _emit_message(self, room_id: str, msg: dict[str, Any]) -> None:
        if self._on_message:
            try:
                self._on_message(room_id, msg)
            except Exception:
                pass

    def _emit_typing(self, room_id: str, is_typing: bool, sender_name: str) -> None:
        if self._on_typing:
            try:
                self._on_typing(room_id, is_typing, sender_name)
            except Exception:
                pass

    def _emit_peer_left(self, room_id: str, reason: str) -> None:
        if self._on_peer_left:
            try:
                self._on_peer_left(room_id, reason)
            except Exception:
                pass

    def _emit_status_change(self, room_id: str, status: str, detail: str) -> None:
        if self._on_status_change:
            try:
                self._on_status_change(room_id, status, detail)
            except Exception:
                pass

    def start(self) -> int:
        """Bind listening TCP socket and start background accept loop."""
        with self._state_lock:
            if self._server_sock is not None:
                return self._listen_port

            self._stop_event.clear()
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind((self._bind_host, self._bind_port))
                srv.listen(16)
                srv.settimeout(0.5)
                bound_port = int(srv.getsockname()[1])
            except Exception:
                self._close_socket_quiet(srv)
                raise

            self._server_sock = srv
            self._listen_port = bound_port
            t = threading.Thread(target=self._accept_loop, args=(srv,), daemon=True)
            self._accept_thread = t
            t.start()
            return bound_port

    def stop(self) -> None:
        """Stop listener, close any active peer socket, and join worker threads quietly."""
        with self._status_lock:
            with self._state_lock:
                self._stop_event.set()
                srv = self._server_sock
                self._server_sock = None
                self._listen_port = 0
                self._pending_sessions.clear()

                active_sock = self._active_sock
                active_room = self._active_room_id
                remote_ep = self._remote_endpoint
                if active_room:
                    self._locally_closed_rooms.add(active_room)
                self._active_sock = None
                self._active_room_id = None
                self._remote_endpoint = None
                self._conn_gen += 1

                accept_t = self._accept_thread
                self._accept_thread = None
                reader_t = self._reader_thread
                self._reader_thread = None
                inbound_ts = list(self._inbound_threads)

            self._close_socket_quiet(srv)
            self._close_socket_quiet(active_sock)

            if active_room:
                self._emit_status_change(active_room, "CLOSED", remote_ep or "")

        self._join_thread_quiet(accept_t)
        self._join_thread_quiet(reader_t)
        for t in inbound_ts:
            self._join_thread_quiet(t)

    def prepare_host_session(self, room_id: str, p2p_secret: str, timeout: float = 3.5) -> None:
        """Register a single-use expected inbound P2P room session with TTL."""
        now = time.monotonic()
        ttl = max(0.05, float(timeout))
        with self._state_lock:
            expired = [rid for rid, (_, exp) in self._pending_sessions.items() if exp <= now]
            for rid in expired:
                del self._pending_sessions[rid]
            self._pending_sessions[str(room_id)] = (str(p2p_secret), now + ttl)

    def _activate_connection(
        self,
        sock: socket.socket,
        room_id: str,
        remote_endpoint: str,
        use_current_thread: bool = False,
    ) -> int:
        """Promote an authenticated socket to the active room connection."""
        old_sock: Optional[socket.socket] = None
        old_room: Optional[str] = None
        old_ep: Optional[str] = None

        with self._status_lock:
            with self._state_lock:
                if self._stop_event.is_set():
                    raise OSError("Peer node is stopping.")

                if self._active_sock is not None:
                    old_sock = self._active_sock
                    old_room = self._active_room_id
                    old_ep = self._remote_endpoint
                    if old_room:
                        self._locally_closed_rooms.add(old_room)

                self._conn_gen += 1
                gen = self._conn_gen
                self._active_room_id = room_id
                self._active_sock = sock
                self._remote_endpoint = remote_endpoint
                self._left_emitted_rooms.discard(room_id)
                self._locally_closed_rooms.discard(room_id)

                if use_current_thread:
                    cur = threading.current_thread()
                    self._inbound_threads.discard(cur)
                    self._reader_thread = cur

            if old_sock is not None:
                self._close_socket_quiet(old_sock)
                if old_room:
                    self._emit_status_change(old_room, "CLOSED", old_ep or "")

            self._emit_status_change(room_id, "CONNECTED", remote_endpoint)

            if not use_current_thread:
                with self._state_lock:
                    if (
                        self._conn_gen == gen
                        and self._active_sock is sock
                        and not self._stop_event.is_set()
                    ):
                        t = threading.Thread(
                            target=self._reader_loop,
                            args=(sock, room_id, gen, remote_endpoint),
                            daemon=True,
                        )
                        self._reader_thread = t
                        t.start()

            return gen

    def _accept_loop(self, srv: socket.socket) -> None:
        while not self._stop_event.is_set():
            try:
                client_sock, addr = srv.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            t = threading.Thread(
                target=self._handle_inbound_client,
                args=(client_sock, addr),
                daemon=True,
            )
            with self._state_lock:
                if self._stop_event.is_set():
                    self._close_socket_quiet(client_sock)
                    break
                self._inbound_threads.add(t)
            t.start()

    def _consume_pending_session(self, room_id: str) -> Optional[str]:
        """Atomically pop pending session for room_id; returns secret if valid and unexpired."""
        now = time.monotonic()
        with self._state_lock:
            expired = [rid for rid, (_, exp) in self._pending_sessions.items() if exp <= now]
            for rid in expired:
                del self._pending_sessions[rid]
            entry = self._pending_sessions.pop(room_id, None)
        if entry is None:
            return None
        secret, expires_at = entry
        if now > expires_at:
            return None
        return secret

    def _handle_inbound_client(self, sock: socket.socket, addr: Any) -> None:
        cur = threading.current_thread()
        promoted = False
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(self.HANDSHAKE_TIMEOUT_S)

            nonce = secrets.token_hex(16)
            send_frame_sync(sock, {"type": "p2p.challenge", "nonce": nonce})

            auth = recv_frame_sync(sock)
            if not isinstance(auth, dict) or auth.get("type") != "p2p.auth":
                return

            room_id = auth.get("roomId")
            auth_nonce = auth.get("nonce")
            sig = auth.get("sig")
            if (
                not isinstance(room_id, str)
                or not room_id
                or not isinstance(auth_nonce, str)
                or not isinstance(sig, str)
            ):
                return

            secret = self._consume_pending_session(room_id)
            if not secret or not hmac.compare_digest(auth_nonce, nonce):
                return

            expected_sig = _compute_hmac_sig(secret, room_id, nonce)
            if not hmac.compare_digest(expected_sig, sig):
                return

            try:
                peer_ip, peer_port = sock.getpeername()[:2]
                remote_endpoint = f"{peer_ip}:{peer_port}"
            except OSError:
                remote_endpoint = f"{addr[0]}:{addr[1]}" if addr else "unknown:0"

            send_frame_sync(sock, {"type": "p2p.ready", "roomId": room_id}, lock=self._send_lock)
            sock.settimeout(None)
            gen = self._activate_connection(sock, room_id, remote_endpoint, use_current_thread=True)
            promoted = True
            self._reader_loop(sock, room_id, gen, remote_endpoint)
        except (OSError, ProtocolError, TimeoutError):
            pass
        finally:
            if not promoted:
                self._close_socket_quiet(sock)
                with self._state_lock:
                    self._inbound_threads.discard(cur)

    def connect_to_peer(
        self,
        room_id: str,
        p2p_secret: str,
        endpoints: list[dict[str, Any]],
        total_timeout: float = 2.5,
    ) -> tuple[bool, str]:
        """Attempt outbound direct TCP connection + HMAC handshake across candidate endpoints."""
        candidates: list[tuple[str, int]] = []
        seen: set[tuple[str, int]] = set()
        for ep in endpoints or []:
            if not isinstance(ep, dict):
                continue
            host = str(ep.get("host") or ep.get("ip") or "").strip()
            try:
                port = int(ep.get("port") or 0)
            except (TypeError, ValueError):
                continue
            if not host or port <= 0 or port > 65535:
                continue
            key = (host, port)
            if key not in seen:
                seen.add(key)
                candidates.append(key)

        if not candidates:
            return False, "No valid peer endpoints"

        deadline = time.monotonic() + max(0.1, float(total_timeout))
        last_error = "Connection timed out"

        for host, port in candidates:
            if self._stop_event.is_set():
                return False, "Peer node stopped"
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break

            attempt_timeout = min(1.2, remaining)
            sock: Optional[socket.socket] = None
            try:
                sock = socket.create_connection((host, port), timeout=attempt_timeout)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

                hs_remaining = deadline - time.monotonic()
                if hs_remaining <= 0:
                    raise TimeoutError("Handshake timeout budget exhausted")
                sock.settimeout(min(self.HANDSHAKE_TIMEOUT_S, hs_remaining))

                challenge = recv_frame_sync(sock)
                if not isinstance(challenge, dict) or challenge.get("type") != "p2p.challenge":
                    raise ProtocolError("Expected p2p.challenge frame")
                nonce = challenge.get("nonce")
                if not isinstance(nonce, str) or not nonce:
                    raise ProtocolError("Missing challenge nonce")

                sig = _compute_hmac_sig(p2p_secret, room_id, nonce)
                send_frame_sync(
                    sock,
                    {"type": "p2p.auth", "roomId": room_id, "nonce": nonce, "sig": sig},
                )

                ready = recv_frame_sync(sock)
                if (
                    not isinstance(ready, dict)
                    or ready.get("type") != "p2p.ready"
                    or ready.get("roomId") != room_id
                ):
                    raise ProtocolError("Peer rejected P2P auth handshake")

                peer_ip, peer_port = sock.getpeername()[:2]
                remote_endpoint = f"{peer_ip}:{peer_port}"
                sock.settimeout(None)

                self._activate_connection(sock, room_id, remote_endpoint, use_current_thread=False)
                return True, remote_endpoint
            except (OSError, ProtocolError, TimeoutError, ValueError) as exc:
                last_error = str(exc) or exc.__class__.__name__
                self._close_socket_quiet(sock)

        return False, last_error

    def _reader_loop(self, sock: socket.socket, room_id: str, gen: int, remote_endpoint: str) -> None:
        leave_reason: Optional[str] = None
        try:
            while not self._stop_event.is_set():
                with self._state_lock:
                    if self._conn_gen != gen:
                        break
                frame = recv_frame_sync(sock)
                if frame is None:
                    break
                ftype = frame.get("type")
                froom = frame.get("roomId")
                if froom and froom != room_id:
                    continue

                if ftype == "p2p.message":
                    msg = {
                        "id": str(frame.get("id") or f"p2p_{uuid.uuid4().hex[:12]}"),
                        "roomId": room_id,
                        "senderId": str(frame.get("senderId") or ""),
                        "sender": str(frame.get("sender") or "Đối phương"),
                        "text": str(frame.get("text") or ""),
                        "timestamp": (
                            frame.get("timestamp")
                            if frame.get("timestamp") is not None
                            else int(time.time() * 1000)
                        ),
                    }
                    self._emit_message(room_id, msg)
                elif ftype == "p2p.typing":
                    self._emit_typing(
                        room_id,
                        bool(frame.get("isTyping")),
                        str(frame.get("sender") or "Đối phương"),
                    )
                elif ftype == "p2p.leave":
                    leave_reason = str(
                        frame.get("reason") or "Đối phương đã rời khỏi cuộc trò chuyện P2P."
                    )
                    break
        except (OSError, ProtocolError):
            pass
        finally:
            with self._state_lock:
                was_active = self._conn_gen == gen and self._active_sock is sock
                if was_active:
                    self._active_sock = None
                    self._active_room_id = None
                    self._remote_endpoint = None
                if self._reader_thread is threading.current_thread():
                    self._reader_thread = None

                locally_closed = room_id in self._locally_closed_rooms
                should_emit_left = (
                    was_active
                    and not locally_closed
                    and not self._stop_event.is_set()
                    and room_id not in self._left_emitted_rooms
                )
                if should_emit_left:
                    self._left_emitted_rooms.add(room_id)

            self._close_socket_quiet(sock)

            if should_emit_left:
                self._emit_peer_left(
                    room_id,
                    leave_reason or "Đối phương đã rời khỏi cuộc trò chuyện P2P.",
                )
            if was_active:
                with self._status_lock:
                    self._emit_status_change(room_id, "CLOSED", remote_endpoint)

    def is_connected(self, room_id: Optional[str] = None) -> bool:
        with self._state_lock:
            if self._active_sock is None or self._active_room_id is None:
                return False
            if room_id is not None:
                return self._active_room_id == room_id
            return True

    def get_remote_endpoint(self) -> Optional[str]:
        with self._state_lock:
            return self._remote_endpoint if self._active_sock is not None else None

    def _get_room_socket(self, room_id: str) -> Optional[socket.socket]:
        with self._state_lock:
            if self._active_sock is not None and self._active_room_id == room_id:
                return self._active_sock
            return None

    def send_chat_message(
        self,
        room_id: str,
        text: str,
        sender_name: str,
        sender_id: str,
    ) -> dict[str, Any]:
        sock = self._get_room_socket(room_id)
        if sock is None:
            raise RuntimeError("No active P2P connection for room.")

        msg = {
            "id": f"p2p_{uuid.uuid4().hex[:12]}",
            "roomId": room_id,
            "senderId": str(sender_id),
            "sender": str(sender_name),
            "text": str(text),
            "timestamp": int(time.time() * 1000),
        }
        send_frame_sync(sock, {"type": "p2p.message", **msg}, lock=self._send_lock)
        return msg

    def send_typing(self, room_id: str, is_typing: bool, sender_name: str) -> None:
        sock = self._get_room_socket(room_id)
        if sock is None:
            return
        try:
            send_frame_sync(
                sock,
                {
                    "type": "p2p.typing",
                    "roomId": room_id,
                    "isTyping": bool(is_typing),
                    "sender": str(sender_name),
                },
                lock=self._send_lock,
            )
        except (OSError, ProtocolError):
            pass

    def send_leave(
        self,
        room_id: str,
        reason: str = "Đối phương đã rời khỏi cuộc trò chuyện P2P.",
    ) -> None:
        with self._state_lock:
            self._locally_closed_rooms.add(room_id)
            sock = self._active_sock if self._active_room_id == room_id else None
        if sock is None:
            return
        try:
            send_frame_sync(
                sock,
                {"type": "p2p.leave", "roomId": room_id, "reason": str(reason)},
                lock=self._send_lock,
            )
        except (OSError, ProtocolError):
            pass

    def close_room(
        self,
        room_id: Optional[str] = None,
        notify_peer: bool = False,
        reason: str = "",
    ) -> None:
        with self._status_lock:
            with self._state_lock:
                if self._active_sock is None or self._active_room_id is None:
                    return
                if room_id is not None and self._active_room_id != room_id:
                    return
                active_room = self._active_room_id
                sock = self._active_sock
                remote_ep = self._remote_endpoint or ""
                self._locally_closed_rooms.add(active_room)
                self._active_sock = None
                self._active_room_id = None
                self._remote_endpoint = None
                self._conn_gen += 1
                reader_t = self._reader_thread
                self._reader_thread = None

            if notify_peer and sock is not None:
                try:
                    send_frame_sync(
                        sock,
                        {
                            "type": "p2p.leave",
                            "roomId": active_room,
                            "reason": reason or "Đối phương đã rời khỏi cuộc trò chuyện P2P.",
                        },
                        lock=self._send_lock,
                    )
                except (OSError, ProtocolError):
                    pass

            self._close_socket_quiet(sock)
            self._emit_status_change(active_room, "CLOSED", remote_ep)

        self._join_thread_quiet(reader_t)
