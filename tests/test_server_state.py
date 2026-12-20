from server.tcp.server_state import ServerRuntimeState


def _user(uid, name):
    return {
        "userId": uid,
        "username": f"user_{uid}",
        "anonymousName": name,
        "avatar": "/images/avatars/avatar_fox.svg",
        "role": "user",
        "status": "ACTIVE",
    }


def test_single_connection_per_user_supersedes_old_socket():
    state = ServerRuntimeState()
    state.register_connection("c1", "192.168.1.10", 50001, writer=object())
    assert state.bind_user("c1", _user("u1", "Mây Trắng"), machine_name="PC-A") is None

    state.register_connection("c2", "192.168.1.11", 50002, writer=object())
    superseded = state.bind_user("c2", _user("u1", "Mây Trắng"), machine_name="PC-B")
    assert superseded == "c1"
    assert state.get_conn_id_by_user("u1") == "c2"


def test_ram_only_room_lifecycle_and_immediate_purge():
    state = ServerRuntimeState()
    state.register_connection("c1", "192.168.1.10", 50001, writer=object())
    state.register_connection("c2", "192.168.1.11", 50002, writer=object())
    state.bind_user("c1", _user("u1", "Ánh Trăng"))
    state.bind_user("c2", _user("u2", "Gió Biển"))

    state.set_seeker("c1", mood_tag="Lắng nghe", note="Sẵn sàng")
    seekers_for_c2 = state.get_available_seekers(exclude_conn_id="c2", exclude_user_id="u2")
    assert any(s["connId"] == "c1" for s in seekers_for_c2)
    seekers_for_c1 = state.get_available_seekers(exclude_conn_id="c1", exclude_user_id="u1")
    assert not any(s["connId"] == "c1" for s in seekers_for_c1)

    room = state.create_room(["c1", "c2"], topic="Áp lực")
    assert room.room_id in state.active_rooms
    assert "c1" not in state.active_seekers

    msg = state.append_room_message(
        room.room_id,
        sender_id="u1",
        sender_name="Ánh Trăng",
        text="Chào bạn, mình đang hơi stress",
        safety_result={"risk_level": "WARNING", "flagged_issues": ["Test"]},
    )
    assert msg is not None
    assert len(state.get_room_messages(room.room_id)) == 1
    assert state.list_active_rooms_snapshot()[0]["highestRisk"] == "WARNING"

    # Disconnecting c1 immediately closes room and purges RAM messages
    teardown = state.unbind_connection("c1")
    assert teardown["closed_room"]["roomId"] == room.room_id
    assert teardown["closed_room"]["notifyConnIds"] == ["c2"]
    assert room.room_id not in state.active_rooms
    assert state.get_room_messages(room.room_id) == []
    assert room.messages == []
    assert state.connections["c2"].current_room_id is None


def test_random_queue_matches_two_live_clients():
    state = ServerRuntimeState()
    state.register_connection("c1", "10.0.0.1", 1001, writer=object())
    state.register_connection("c2", "10.0.0.2", 1002, writer=object())
    state.bind_user("c1", _user("u1", "A"))
    state.bind_user("c2", _user("u2", "B"))

    assert state.join_queue("c1", topic="Tất cả") is None
    matched = state.join_queue("c2", topic="Tất cả")
    assert matched is not None
    assert matched["connId"] == "c1"
    assert state.waiting_queue == []
