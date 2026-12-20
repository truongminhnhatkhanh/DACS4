import asyncio
import socket
import time
import uuid
from typing import Any, Callable, Optional

from server.config.db import init_db
from server.models.adminInspectorModel import (
    log_server_event,
    moderate_post_admin,
    resolve_report_admin,
)
from server.models.notificationModel import create_notification
from server.models.postModel import get_post_by_id
from server.models.userModel import get_user_by_id, update_user_status
from server.tcp.handlers import ActionError, create_rate_limiter, dispatch_action
from server.tcp.protocol import make_event, make_response, read_frame_async, write_frame_async
from server.tcp.server_state import DEFAULT_AI_SEEKERS, ServerRuntimeState

HEARTBEAT_TIMEOUT_SECONDS = 45.0
HEARTBEAT_CHECK_INTERVAL_SECONDS = 15.0


class HeliTcpServer:
    """Asyncio pure-TCP Server (HELI-TCP/1.0) with full Server Desktop inspection & control."""

    def __init__(
        self,
        on_ui_event: Optional[Callable[[str, dict[str, Any]], None]] = None,
        auto_init_db: bool = False,
    ) -> None:
        self.state = ServerRuntimeState()
        self.rate_limiter = create_rate_limiter()
        self.on_ui_event = on_ui_event
        self.auto_init_db = auto_init_db
        self._server: Optional[asyncio.AbstractServer] = None
        self._watchdog_task: Optional[asyncio.Task] = None
        self._client_tasks: set[asyncio.Task] = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self.bound_host: str = ""
        self.bound_port: int = 0
        self.running: bool = False
        self.total_packets: int = 0

    def emit_ui(self, kind: str, data: Optional[dict[str, Any]] = None) -> None:
        if self.on_ui_event:
            try:
                self.on_ui_event(kind, data or {})
            except Exception:
                pass

    async def start(self, host: str = "0.0.0.0", port: int = 9000) -> None:
        if self.running:
            return
        if self.auto_init_db:
            await asyncio.to_thread(init_db)

        self.loop = asyncio.get_running_loop()
        self._server = await asyncio.start_server(self._handle_client, host, port)
        sock = self._server.sockets[0]
        sockname = sock.getsockname()
        self.bound_host = sockname[0]
        self.bound_port = int(sockname[1])
        self.running = True
        self._watchdog_task = asyncio.create_task(self._heartbeat_watchdog())
        self.emit_ui("server_started", {"host": self.bound_host, "port": self.bound_port})

    async def stop(self) -> None:
        if not self.running:
            return
        self.running = False
        if self._watchdog_task:
            self._watchdog_task.cancel()
            try:
                await self._watchdog_task
            except asyncio.CancelledError:
                pass
            self._watchdog_task = None

        shutdown_reason = "Máy chủ HELI tạm dừng hoặc đang khởi động lại."
        for cid in list(self.state.connections.keys()):
            await self.send_event(cid, "server.shutting_down", {"reason": shutdown_reason})
            await self._close_writer_quiet(cid)

        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

        if self._client_tasks:
            pending = [t for t in list(self._client_tasks) if not t.done()]
            for t in pending:
                t.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)
            self._client_tasks.clear()

        self.emit_ui("server_stopped", {})

    async def _heartbeat_watchdog(self) -> None:
        try:
            while self.running:
                await asyncio.sleep(HEARTBEAT_CHECK_INTERVAL_SECONDS)
                now = time.time()
                stale_cids = [
                    cid for cid, conn in list(self.state.connections.items())
                    if (now - conn.last_seen) > HEARTBEAT_TIMEOUT_SECONDS
                ]
                for cid in stale_cids:
                    await self._close_writer_quiet(cid)
        except asyncio.CancelledError:
            pass

    async def _close_writer_quiet(self, conn_id: str) -> None:
        conn = self.state.get_connection(conn_id)
        if not conn:
            return
        try:
            conn.writer.close()
        except Exception:
            pass

    async def _write_envelope(self, conn_id: str, envelope: dict[str, Any]) -> bool:
        conn = self.state.get_connection(conn_id)
        if not conn:
            return False
        try:
            async with conn.write_lock:
                await write_frame_async(conn.writer, envelope)
                conn.packets_out += 1
                self.total_packets += 1
                label = envelope.get("action") or envelope.get("event") or envelope.get("type")
                self.emit_ui("packet", {
                    "dir": "OUT",
                    "endpoint": f"{conn.ip}:{conn.port}",
                    "connId": conn_id,
                    "label": label,
                    "totalPackets": self.total_packets,
                })
            return True
        except Exception:
            return False

    async def send_event(self, conn_id: str, event_name: str, data: Optional[dict[str, Any]] = None) -> bool:
        return await self._write_envelope(conn_id, make_event(event_name, data))

    async def broadcast_event(
        self,
        event_name: str,
        data: Optional[dict[str, Any]] = None,
        skip_conn_id: Optional[str] = None,
    ) -> None:
        for cid in list(self.state.connections.keys()):
            if skip_conn_id and cid == skip_conn_id:
                continue
            await self.send_event(cid, event_name, data)

    async def push_notification_to_user(self, user_id: str, notif: Optional[dict[str, Any]]) -> None:
        if not notif:
            return
        cid = self.state.get_conn_id_by_user(user_id)
        if cid:
            await self.send_event(cid, "notification.new", {"notification": notif})

    async def bind_authenticated_conn(
        self,
        conn_id: str,
        user_dict: dict[str, Any],
        machine_name: Optional[str] = None,
    ) -> None:
        superseded_cid = self.state.bind_user(conn_id, user_dict, machine_name=machine_name)
        if superseded_cid and superseded_cid in self.state.connections:
            await self.kick_connection(
                superseded_cid,
                "Tài khoản của bạn đã đăng nhập trên phiên kết nối TCP mới.",
                locked=False,
            )
        conn = self.state.get_connection(conn_id)
        if conn:
            self.emit_ui("client_updated", conn.to_dict())

    async def _notify_room_closed(self, closed_info: dict[str, Any]) -> None:
        for target_cid in closed_info.get("notifyConnIds", []):
            await self.send_event(target_cid, "chat.peer_disconnected", {
                "roomId": closed_info["roomId"],
                "message": closed_info["reason"],
            })
        self.emit_ui("room_closed", {"roomId": closed_info["roomId"]})

    async def _handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        current_task = asyncio.current_task()
        if current_task is not None:
            self._client_tasks.add(current_task)
        raw_sock = writer.get_extra_info("socket")
        if raw_sock is not None:
            try:
                raw_sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except Exception:
                pass

        peer = writer.get_extra_info("peername") or ("unknown", 0)
        peer_ip = str(peer[0])
        peer_port = int(peer[1]) if len(peer) > 1 else 0
        conn_id = f"conn_{uuid.uuid4().hex[:8]}"
        conn = self.state.register_connection(conn_id, peer_ip, peer_port, writer)

        await asyncio.to_thread(
            log_server_event,
            "CONNECT",
            conn_id=conn_id,
            ip_address=peer_ip,
            port=peer_port,
            details=f"Kết nối TCP mới từ {peer_ip}:{peer_port}",
        )
        self.emit_ui("client_connected", conn.to_dict())

        try:
            while self.running:
                frame = await read_frame_async(reader)
                if frame is None:
                    break

                conn.last_seen = time.time()
                conn.packets_in += 1
                self.total_packets += 1

                if frame.get("type") != "req":
                    continue

                req_id = str(frame.get("id") or "")
                action = str(frame.get("action") or "")
                self.emit_ui("packet", {
                    "dir": "IN",
                    "endpoint": f"{peer_ip}:{peer_port}",
                    "connId": conn_id,
                    "label": action,
                    "totalPackets": self.total_packets,
                })

                try:
                    data = await dispatch_action(self, conn_id, frame)
                    resp = make_response(req_id, ok=True, status=200, data=data)
                except ActionError as ae:
                    resp = make_response(req_id, ok=False, status=ae.status, error=ae.detail)
                except Exception as exc:
                    resp = make_response(req_id, ok=False, status=500, error=f"Lỗi xử lý máy chủ: {exc}")

                await self._write_envelope(conn_id, resp)
        except Exception as exc:
            print(f"[TCP Server] Ngắt bất thường {conn_id} ({peer_ip}:{peer_port}): {exc}")
        finally:
            teardown = self.state.unbind_connection(conn_id)
            if self.running and teardown.get("closed_room"):
                await self._notify_room_closed(teardown["closed_room"])
            if self.running and teardown.get("was_seeker"):
                await self.broadcast_event(
                    "seekers.updated",
                    {"seekersCount": len(self.state.active_seekers) + len(DEFAULT_AI_SEEKERS)},
                )
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

            c = teardown.get("connection")
            await asyncio.to_thread(
                log_server_event,
                "DISCONNECT",
                conn_id=conn_id,
                ip_address=peer_ip,
                port=peer_port,
                user_id=c.user_id if c else None,
                anonymous_name=c.anonymous_name if c else None,
                details=f"Ngắt kết nối {peer_ip}:{peer_port}",
            )
            self.emit_ui("client_disconnected", {"connId": conn_id})
            if current_task is not None:
                self._client_tasks.discard(current_task)

    # ---- SERVER MANAGER ADMIN ACTIONS ----
    async def kick_connection(self, conn_id: str, reason: str, locked: bool = False) -> bool:
        conn = self.state.get_connection(conn_id)
        if not conn:
            return False
        await self.send_event(conn_id, "server.force_disconnect", {"reason": reason, "locked": bool(locked)})
        await asyncio.to_thread(
            log_server_event,
            "KICK",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=conn.user_id,
            anonymous_name=conn.anonymous_name,
            details=reason,
        )
        await self._close_writer_quiet(conn_id)
        return True

    async def suspend_user_and_kick(self, user_id: str, reason: str = "Tài khoản bị khóa bởi Quản trị viên.") -> bool:
        target = await asyncio.to_thread(get_user_by_id, user_id)
        if not target or target.get("role") == "admin":
            return False
        await asyncio.to_thread(update_user_status, user_id, "SUSPENDED")
        cid = self.state.get_conn_id_by_user(user_id)
        if cid:
            await self.kick_connection(cid, reason, locked=True)
        await asyncio.to_thread(
            log_server_event,
            "SUSPEND",
            user_id=user_id,
            anonymous_name=target.get("anonymousName"),
            details=reason,
        )
        self.emit_ui("users_updated", {"userId": user_id, "status": "SUSPENDED"})
        return True

    async def activate_user(self, user_id: str) -> bool:
        target = await asyncio.to_thread(get_user_by_id, user_id)
        if not target:
            return False
        await asyncio.to_thread(update_user_status, user_id, "ACTIVE")
        await asyncio.to_thread(
            log_server_event,
            "ACTIVATE",
            user_id=user_id,
            anonymous_name=target.get("anonymousName"),
            details="Mở khóa tài khoản",
        )
        self.emit_ui("users_updated", {"userId": user_id, "status": "ACTIVE"})
        return True

    async def send_admin_notice(
        self,
        target_conn_id: Optional[str],
        title: str,
        message: str,
        severity: str = "info",
    ) -> int:
        payload = {
            "title": title,
            "message": message,
            "severity": severity,
            "fromAdmin": True,
            "timestamp": int(time.time() * 1000),
        }
        sent_count = 0
        targets = [target_conn_id] if target_conn_id else list(self.state.connections.keys())
        for cid in targets:
            if cid and await self.send_event(cid, "server.notice", payload):
                sent_count += 1
                conn = self.state.get_connection(cid)
                if conn and conn.user_id:
                    notif = await asyncio.to_thread(
                        create_notification,
                        user_id=conn.user_id,
                        title=f"📢 {title}",
                        message=message,
                        notif_type="ADMIN_NOTICE",
                    )
                    await self.push_notification_to_user(conn.user_id, notif)
        await asyncio.to_thread(
            log_server_event,
            "NOTICE",
            conn_id=target_conn_id,
            details=f"{title}: {message[:200]}",
        )
        return sent_count

    async def intervene_room(self, room_id: str, text: str) -> Optional[dict[str, Any]]:
        room = self.state.active_rooms.get(room_id)
        clean_text = str(text or "").strip()
        if not room or not clean_text:
            return None
        msg = self.state.append_room_message(
            room_id,
            sender_id="admin-master-id",
            sender_name="Quản trị viên Hệ thống",
            text=clean_text,
            sender_role="admin",
            safety_result={"risk_level": "SAFE", "flagged_issues": []},
        )
        for cid in room.conn_ids:
            await self.send_event(cid, "chat.message_received", msg)
        await asyncio.to_thread(
            log_server_event,
            "ROOM_INTERVENE",
            details=f"Can thiệp phòng {room_id}: {clean_text[:150]}",
        )
        self.emit_ui("room_message", {"room": room.to_snapshot(include_messages=False), "message": msg})
        return msg

    async def close_room_admin(
        self,
        room_id: str,
        reason: str = "Phòng chat đã được Quản trị viên đóng.",
    ) -> Optional[dict[str, Any]]:
        closed = self.state.close_room(room_id, initiator_conn_id=None, reason=reason)
        if not closed:
            return None
        await self._notify_room_closed(closed)
        await asyncio.to_thread(
            log_server_event,
            "ROOM_CLOSED_ADMIN",
            details=f"Đóng phòng {room_id}: {reason}",
        )
        return closed

    async def close_tracker_metadata_admin(self, room_id: str) -> bool:
        """Drop room signaling metadata from Tracker RAM without disconnecting peers."""
        closed = self.state.close_tracker_metadata(room_id)
        if not closed:
            return False
        await asyncio.to_thread(
            log_server_event,
            "TRACKER_METADATA_CLOSED",
            details=f"Đóng tín hiệu Tracker cho phòng {room_id}",
        )
        for cid in closed.get("affectedConnIds", []):
            conn = self.state.get_connection(cid)
            if conn:
                self.emit_ui("client_updated", conn.to_dict())
        self.emit_ui("room_closed", {"roomId": room_id})
        return True

    async def moderate_post_and_notify(
        self,
        post_id: str,
        status: str,
        reason: Optional[str] = None,
    ) -> dict[str, Any]:
        updated = await asyncio.to_thread(moderate_post_admin, post_id, status, reason)
        author_id = updated.get("userId") or updated.get("user_id")
        if author_id:
            if updated["status"] == "APPROVED":
                title = "✅ Bài viết đã được Quản trị viên phê duyệt"
                msg = "Bài viết của bạn đã hiển thị công khai trên Bảng tin."
            elif updated["status"] == "REJECTED":
                title = "⛔ Bài viết bị từ chối / ẩn bởi Quản trị viên"
                msg = f"Lý do kiểm duyệt: {reason or 'Không phù hợp quy định cộng đồng.'}"
            else:
                title = "⏳ Bài viết được chuyển về trạng thái chờ duyệt"
                msg = "Bài viết của bạn đang được Quản trị viên xem xét lại."
            notif = await asyncio.to_thread(
                create_notification,
                user_id=author_id,
                title=title,
                message=msg,
                notif_type="POST_MODERATED",
            )
            await self.push_notification_to_user(author_id, notif)
        await asyncio.to_thread(
            log_server_event,
            "POST_MODERATED",
            user_id=author_id,
            details=f"Bài {post_id[:8]} -> {updated['status']} ({reason or ''})",
        )
        self.emit_ui("posts_updated", {"postId": post_id, "status": updated["status"]})
        return updated

    async def resolve_report_and_notify(
        self,
        report_id: str,
        status: str,
        delete_post: bool = False,
        suspend_author: bool = False,
    ) -> dict[str, Any]:
        res = await asyncio.to_thread(
            resolve_report_admin,
            report_id=report_id,
            status=status,
            resolved_by="admin-master-id",
            delete_reported_post=delete_post,
            suspend_author=suspend_author,
        )
        if res.get("authorSuspended") and res.get("authorId"):
            cid = self.state.get_conn_id_by_user(res["authorId"])
            if cid:
                await self.kick_connection(cid, "Tài khoản bị khóa sau khi xác nhận báo cáo vi phạm.", locked=True)
            self.emit_ui("users_updated", {"userId": res["authorId"], "status": "SUSPENDED"})
        elif res.get("postDeleted") and res.get("authorId"):
            notif = await asyncio.to_thread(
                create_notification,
                user_id=res["authorId"],
                title="🗑️ Bài viết bị gỡ do vi phạm quy định",
                message="Quản trị viên đã xử lý báo cáo và gỡ bài viết của bạn.",
                notif_type="POST_REMOVED",
            )
            await self.push_notification_to_user(res["authorId"], notif)

        await asyncio.to_thread(
            log_server_event,
            "REPORT_RESOLVED",
            user_id=res.get("authorId"),
            details=f"Báo cáo {report_id[:8]} -> {status} (xóa bài={delete_post}, khóa user={suspend_author})",
        )
        self.emit_ui("reports_updated", res)
        return res

    async def delete_post_and_notify(self, post_id: str) -> bool:
        from server.models.postModel import delete_post

        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            return False
        author_id = post.get("userId") or post.get("user_id")
        await asyncio.to_thread(delete_post, post_id, user_id=None, is_admin=True)
        if author_id:
            notif = await asyncio.to_thread(
                create_notification,
                user_id=author_id,
                title="🗑️ Quản trị viên đã gỡ bài viết",
                message="Một bài viết của bạn đã bị Quản trị viên xóa khỏi hệ thống.",
                notif_type="POST_REMOVED",
            )
            await self.push_notification_to_user(author_id, notif)
        await asyncio.to_thread(log_server_event, "POST_DELETED", user_id=author_id, details=f"Xóa bài {post_id[:8]}")
        self.emit_ui("posts_updated", {"postId": post_id, "deleted": True})
        return True

    async def delete_comment_and_notify(self, comment_id: str) -> bool:
        from server.models.commentModel import delete_comment, get_comment_by_id

        comment = await asyncio.to_thread(get_comment_by_id, comment_id)
        if not comment:
            return False
        await asyncio.to_thread(delete_comment, comment_id, user_id=None, is_admin=True)
        await asyncio.to_thread(
            log_server_event,
            "COMMENT_DELETED",
            user_id=comment.get("userId") or comment.get("user_id"),
            details=f"Xóa bình luận {comment_id[:8]}",
        )
        self.emit_ui("posts_updated", {"commentId": comment_id, "deleted": True})
        return True
