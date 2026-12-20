import time
import tkinter as tk
import pytest

from server.config import db
from server.services import aiModerationService, geminiClient


@pytest.fixture
def isolated_ui_store(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    return store_file


def test_server_desktop_app_starts_tcp_and_shuts_down(isolated_ui_store, tk_root):
    from desktop.server_app import HeliServerApp, detect_lan_ips

    ips = detect_lan_ips()
    assert isinstance(ips, list)
    assert len(ips) >= 1

    win = tk.Toplevel(tk_root)
    win.withdraw()
    app = None
    try:
        app = HeliServerApp(win, auto_start=False, default_host="127.0.0.1", default_port=0)
        app.start_server()

        deadline = time.time() + 5.0
        while not app.tcp_server.running and time.time() < deadline:
            tk_root.update()
            time.sleep(0.05)

        assert app.tcp_server.running is True
        assert app.tcp_server.bound_port > 0
        tk_root.update()

        app.stop_server()
        deadline2 = time.time() + 5.0
        while app.tcp_server.running and time.time() < deadline2:
            tk_root.update()
            time.sleep(0.05)
        assert app.tcp_server.running is False
    finally:
        if app is not None:
            app.shutdown()
        try:
            win.destroy()
        except Exception:
            pass


def test_client_desktop_app_connects_registers_and_switches_views(isolated_ui_store, tmp_path, tk_root):
    from desktop.client_app import HeliClientApp
    from desktop.server_app import HeliServerApp

    srv_win = tk.Toplevel(tk_root)
    srv_win.withdraw()
    cli_win = tk.Toplevel(tk_root)
    cli_win.withdraw()
    srv_app = None
    cli_app = None
    try:
        srv_app = HeliServerApp(srv_win, auto_start=False, default_host="127.0.0.1", default_port=0)
        srv_app.start_server()
        deadline = time.time() + 5.0
        while not srv_app.tcp_server.running and time.time() < deadline:
            tk_root.update()
            time.sleep(0.05)
        port = srv_app.tcp_server.bound_port

        cli_app = HeliClientApp(
            cli_win,
            session_file=tmp_path / "cli_session.json",
            cache_dir=tmp_path / "cli_cache",
            auto_resume=False,
        )
        cli_app.host_var.set("127.0.0.1")
        cli_app.port_var.set(str(port))
        cli_app.connect_to_server()

        deadline2 = time.time() + 5.0
        while not cli_app.tcp.connected and time.time() < deadline2:
            tk_root.update()
            time.sleep(0.05)
        assert cli_app.tcp.connected is True

        # Authenticate as guest over TCP and enter workspace
        cli_app.start_guest_session(show_popup=False)
        deadline3 = time.time() + 5.0
        while not cli_app.current_user and time.time() < deadline3:
            tk_root.update()
            time.sleep(0.05)
        assert cli_app.current_user is not None

        for view_key in ("feed", "chat", "mood", "relax", "saved", "notifications", "profile"):
            cli_app.switch_view(view_key)
            tk_root.update()

        assert len(srv_app.tcp_server.state.connections) == 1
    finally:
        if cli_app is not None:
            cli_app.shutdown()
        if srv_app is not None:
            srv_app.shutdown()
        try:
            cli_win.destroy()
        except Exception:
            pass
        try:
            srv_win.destroy()
        except Exception:
            pass
