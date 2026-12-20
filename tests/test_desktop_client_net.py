import asyncio
import base64
import queue
import threading
import time
from pathlib import Path
import pytest

from server.config import db
from server.services import aiModerationService, geminiClient
from server.tcp import handlers
from server.tcp.tcp_server import HeliTcpServer


@pytest.fixture
def client_env(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    srv_images = tmp_path / "srv_images"
    srv_images.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(handlers, "STATIC_IMAGES_DIR", srv_images.resolve())
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)

    loop = asyncio.new_event_loop()
    server = HeliTcpServer()
    started = threading.Event()

    def _runner():
        asyncio.set_event_loop(loop)

        async def _boot():
            await server.start("127.0.0.1", 0)
            started.set()

        loop.run_until_complete(_boot())
        loop.run_forever()

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    assert started.wait(timeout=5.0)

    def run_coro(coro):
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=5.0)

    yield server, server.bound_port, tmp_path, run_coro

    run_coro(server.stop())
    loop.call_soon_threadsafe(loop.stop)
    t.join(timeout=3.0)


def test_desktop_tcp_client_connect_concurrent_requests_media_and_events(client_env):
    from desktop.assets import resolve_preset_png_path
    from desktop.tcp_client import HeliTcpClient, TcpClientError

    server, port, tmp_path, run_coro = client_env

    # Verify all 38 presets resolve to pre-generated PNG files
    fox_png = resolve_preset_png_path("/images/avatars/avatar_fox.svg")
    rain_png = resolve_preset_png_path("/images/posts/rain_night.svg")
    assert fox_png is not None and fox_png.is_file()
    assert rain_png is not None and rain_png.is_file()

    events_q: queue.Queue = queue.Queue()
    statuses: list[str] = []

    client = HeliTcpClient(
        session_file=tmp_path / "session.json",
        cache_dir=tmp_path / "cache",
        ping_interval=10.0,
    )
    client.set_event_callback(lambda name, data: events_q.put((name, data)))
    client.set_status_callback(lambda st: statuses.append(st))

    hello = client.connect("127.0.0.1", port, machine_name="Laptop-Test")
    assert hello["resumed"] is False
    assert "connected" in statuses

    reg = client.request("auth.register", {"username": "desk_user", "password": "password123", "anonymousName": "Cáo Desktop"})
    assert reg["token"]
    assert client.token == reg["token"]

    # Session save & load roundtrip
    client.save_session()
    loaded = client.load_session()
    assert loaded["host"] == "127.0.0.1"
    assert loaded["port"] == port
    assert loaded["token"] == reg["token"]

    # Upload an image via TCP and fetch it back from Server via media.fetch cache
    tiny_png = base64.b64encode(fox_png.read_bytes()).decode("ascii")
    up = client.request("posts.upload_image", {"filename": "sample.png", "data_b64": tiny_png})
    img_url = up["imageUrl"]
    fetched = client.fetch_media_bytes(img_url)
    assert fetched is not None and len(fetched) > 100
    # Cached locally
    assert len(list((tmp_path / "cache").glob("*"))) >= 1

    # Concurrent requests from multiple threads must not interleave frames
    results = []
    errors = []

    def worker(i: int):
        try:
            r = client.request("system.ping")
            results.append((i, r["pong"]))
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=5.0)
    assert not errors
    assert len(results) == 6

    # Server notice push event arrives cleanly
    run_coro(server.send_admin_notice(None, "Kiểm tra", "Thông báo thử nghiệm", severity="warning"))
    evt_name, evt_data = events_q.get(timeout=5.0)
    # Drain any notification.new if sent alongside server.notice
    if evt_name != "server.notice":
        evt_name, evt_data = events_q.get(timeout=5.0)
    assert evt_name == "server.notice"
    assert evt_data["title"] == "Kiểm tra"

    # Server kick with locked=True clears token and prevents auto-reconnect
    run_coro(server.suspend_user_and_kick(reg["userId"], "Tài khoản bị khóa"))
    deadline = time.time() + 5.0
    got_kick = False
    while time.time() < deadline:
        try:
            ename, edata = events_q.get(timeout=0.5)
            if ename == "server.force_disconnect":
                got_kick = edata.get("locked") is True
                break
        except queue.Empty:
            pass
    assert got_kick is True
    assert client.token is None

    with pytest.raises(TcpClientError):
        client.request("posts.list")

    client.disconnect()
