from __future__ import annotations

import base64
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable, Optional

from client.tcp_client import HeliTcpClient
from shared.assets import load_pil_image, pil_to_photo_image
from shared.theme import COLORS, FONTS, ScrollableFrame, bind_tk_lifecycle_cleanup, center_window, make_card

MOOD_TAGS = ["Buồn bã", "Áp lực", "Cô đơn", "Lo âu", "Bình yên", "Biết ơn", "Hy vọng", "Vui vẻ"]
REPORT_REASONS = [
    "Ngôn từ thù ghét / Công kích",
    "Dấu hiệu tự hại / Tiêu cực nghiêm trọng",
    "Lừa đảo tài chính / Dụ dỗ việc làm",
    "Spam / Quấy rối / Nội dung nhạy cảm",
    "Lộ thông tin cá nhân (PII)",
]


def show_recovery_code_dialog(parent: tk.Misc, recovery_code: str, title: str = "Mã khôi phục ẩn danh O(1)") -> None:
    win = tk.Toplevel(parent)
    win.title(title)
    win.configure(bg=COLORS["bg_card"])
    win.transient(parent)
    win.grab_set()

    tk.Label(
        win,
        text="🔑 Lưu lại Mã khôi phục bí mật của bạn",
        bg=COLORS["bg_card"],
        fg=COLORS["primary_dark"],
        font=FONTS["h1"],
        wraplength=460,
        justify="center",
    ).pack(padx=18, pady=(18, 6))
    tk.Label(
        win,
        text="HELI không yêu cầu Email/SĐT. Hãy giữ mã này để khôi phục tài khoản khi quên mật khẩu hoặc đổi máy:",
        bg=COLORS["bg_card"],
        fg=COLORS["text_muted"],
        wraplength=450,
        justify="center",
    ).pack(padx=18, pady=(0, 12))

    ent = tk.Entry(win, font=("Consolas", 14, "bold"), justify="center", bg=COLORS["primary_soft"], fg=COLORS["text"], relief="flat")
    ent.insert(0, recovery_code)
    ent.configure(state="readonly")
    ent.pack(fill="x", padx=36, pady=(0, 12), ipady=8)

    btns = tk.Frame(win, bg=COLORS["bg_card"])
    btns.pack(pady=(4, 16))

    def _copy():
        win.clipboard_clear()
        win.clipboard_append(recovery_code)
        messagebox.showinfo("Đã sao chép", "Đã copy mã khôi phục vào bộ nhớ tạm.", parent=win)

    ttk.Button(btns, text="📋 Sao chép mã", style="Info.TButton", command=_copy).pack(side="left", padx=6)
    ttk.Button(btns, text="Đã lưu, đóng", style="Primary.TButton", command=win.destroy).pack(side="left", padx=6)

    center_window(win, 500, 280)
    win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())


def show_ai_moderation_or_crisis_dialog(
    parent: tk.Misc,
    error_msg: Any,
    title: str = "Nội dung chưa được duyệt",
) -> tk.Toplevel:
    """Display dedicated crisis hotline support dialog or structured AI moderation rejection."""
    raw = str(error_msg or "").strip()
    is_crisis = "[CRISIS_HOTLINE]" in raw or ("111" in raw and "1900 6006" in raw) or "1900 6006" in raw
    clean_msg = raw.replace("[CRISIS_HOTLINE]", "").strip() or "Nội dung chưa phù hợp với tiêu chuẩn cộng đồng."

    win = tk.Toplevel(parent)
    win.configure(bg=COLORS["warning_soft"] if is_crisis else COLORS["bg_card"])
    win.transient(parent)
    win.grab_set()

    if is_crisis:
        win.title("💛 Bạn không đơn độc — Hỗ trợ Khủng hoảng Tâm lý")

        card = make_card(win, pad=16, bg=COLORS["bg_card"])
        card.pack(fill="both", expand=True, padx=14, pady=14)
        tk.Label(
            card,
            text="💛 HELI luôn lắng nghe và ở bên bạn",
            bg=COLORS["bg_card"],
            fg=COLORS["warning"],
            font=FONTS["h1"],
            wraplength=500,
            justify="left",
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(
            card,
            text=clean_msg,
            bg=COLORS["bg_card"],
            fg=COLORS["text"],
            wraplength=500,
            justify="left",
            font=FONTS["body"],
        ).pack(anchor="w", pady=(0, 10))

        hotline_box = tk.Frame(card, bg=COLORS["danger_soft"], padx=12, pady=10)
        hotline_box.pack(fill="x", pady=(0, 12))
        tk.Label(
            hotline_box,
            text="📞 Hỗ trợ Khẩn cấp Miễn phí / 24-7:",
            bg=COLORS["danger_soft"],
            fg=COLORS["danger"],
            font=FONTS["bold"],
        ).pack(anchor="w")
        tk.Label(
            hotline_box,
            text="• Tổng đài Quốc gia Bảo vệ Trẻ em & Phụ nữ: 111\n• Đường dây nóng Ngày Mai (Hỗ trợ Tâm lý): 1900 6006",
            bg=COLORS["danger_soft"],
            fg=COLORS["text"],
            wraplength=475,
            justify="left",
            font=FONTS["body"],
        ).pack(anchor="w", pady=(4, 0))

        ttk.Button(card, text="Tôi đã hiểu, đóng", style="Primary.TButton", command=win.destroy).pack(anchor="e")
        center_window(win, 580, 410)
    else:
        win.title(title)

        card = make_card(win, pad=16, bg=COLORS["bg_card"])
        card.pack(fill="both", expand=True, padx=14, pady=14)
        tk.Label(
            card,
            text="🛡️ AI Moderation — Nội dung cần điều chỉnh",
            bg=COLORS["bg_card"],
            fg=COLORS["danger"],
            font=FONTS["h2"],
            wraplength=540,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))
        tk.Label(
            card,
            text=clean_msg,
            bg=COLORS["danger_soft"],
            fg=COLORS["text"],
            padx=12,
            pady=10,
            wraplength=510,
            justify="left",
            font=FONTS["body"],
        ).pack(fill="x", pady=(0, 10))
        tk.Label(
            card,
            text="Gợi ý: Hãy diễn đạt cảm xúc nhẹ nhàng hơn và tránh từ ngữ công kích hoặc thông tin rủi ro.",
            bg=COLORS["bg_card"],
            fg=COLORS["text_muted"],
            wraplength=510,
            justify="left",
            font=FONTS["small"],
        ).pack(anchor="w", pady=(0, 12))
        ttk.Button(card, text="Đóng & Chỉnh sửa", style="Primary.TButton", command=win.destroy).pack(anchor="e")
        center_window(win, 580, 320)

    win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())
    return win


def open_post_composer_dialog(
    parent: tk.Misc,
    tcp: HeliTcpClient,
    run_bg: Callable,
    existing_post: Optional[dict[str, Any]] = None,
    on_saved: Optional[Callable[[dict[str, Any]], None]] = None,
) -> None:
    win = tk.Toplevel(parent)
    win.title("Chỉnh sửa tâm sự" if existing_post else "Chia sẻ tâm sự mới")
    win.configure(bg=COLORS["bg_app"])
    win.transient(parent)
    win.grab_set()
    bind_tk_lifecycle_cleanup(win)

    card = make_card(win, pad=16)
    card.pack(fill="both", expand=True, padx=14, pady=14)

    tk.Label(card, text="Bạn đang cảm thấy thế nào?", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")

    top_row = tk.Frame(card, bg=COLORS["bg_card"])
    top_row.pack(fill="x", pady=(6, 10))
    mood_var = tk.StringVar(master=win, value=(existing_post.get("moodTag") if existing_post else None) or "Buồn bã")
    ttk.Combobox(top_row, textvariable=mood_var, values=MOOD_TAGS, state="readonly", width=16).pack(side="left")

    priv_var = tk.BooleanVar(master=win, value=bool(existing_post.get("isPrivate") or existing_post.get("is_private")) if existing_post else False)
    ttk.Checkbutton(top_row, text="🔒 Chỉ mình tôi (Nhật ký riêng tư)", variable=priv_var).pack(side="left", padx=14)

    txt = tk.Text(card, height=8, wrap="word", font=FONTS["body"], bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
    txt.pack(fill="both", expand=True, pady=(0, 10))
    if existing_post:
        txt.insert("1.0", existing_post.get("content") or "")

    # Image selection
    img_var = tk.StringVar(master=win, value=(existing_post.get("imageUrl") if existing_post else None) or "")
    img_row = tk.Frame(card, bg=COLORS["bg_card"])
    img_row.pack(fill="x", pady=(0, 10))
    lbl_img = tk.Label(img_row, text=f"Ảnh minh họa: {img_var.get() or 'Không chọn'}", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"])
    lbl_img.pack(side="left", fill="x", expand=True)

    def _pick_preset():
        pwin = tk.Toplevel(win)
        pwin.title("Chọn tranh minh họa có sẵn")
        pwin.configure(bg=COLORS["bg_app"])
        center_window(pwin, 620, 480)
        pwin.transient(win)
        pwin.grab_set()
        sf = ScrollableFrame(pwin)
        sf.pack(fill="both", expand=True, padx=10, pady=10)
        refs: list[Any] = []
        cache: dict[Any, Any] = {}

        def _fetch_all():
            res = tcp.request("posts.presets")
            items = []
            for item in res.get("images", []):
                pil_img = load_pil_image(item["url"], (160, 90), tcp_client=tcp)
                items.append((item, pil_img))
            return items

        def _render(items, err):
            if not pwin.winfo_exists():
                return
            if err:
                messagebox.showerror("Lỗi", str(err), parent=pwin)
                return
            for idx, (item, pil_img) in enumerate(items or []):
                r, c = divmod(idx, 3)
                box = make_card(sf.inner, pad=6)
                box.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
                ph = pil_to_photo_image(pil_img, master=pwin, cache_key=(item["url"], (160, 90)), photo_cache=cache)
                if ph:
                    refs.append(ph)
                    tk.Label(box, image=ph, bg=COLORS["bg_card"]).pack()
                tk.Label(box, text=item["title"], bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(pady=(4, 2))
                ttk.Button(
                    box,
                    text="Chọn",
                    style="Secondary.TButton",
                    command=lambda u=item["url"], t=item["title"]: (img_var.set(u), lbl_img.configure(text=f"Ảnh: {t}"), pwin.destroy()),
                ).pack()
        pwin._refs = refs
        run_bg(_fetch_all, _render)

    def _upload_file():
        fpath = filedialog.askopenfilename(
            parent=win,
            title="Chọn ảnh từ máy tính",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.gif")],
        )
        if not fpath:
            return
        p = Path(fpath)
        if p.stat().st_size > 10 * 1024 * 1024:
            messagebox.showerror("Ảnh quá lớn", "Dung lượng ảnh tối đa là 10MB.", parent=win)
            return
        raw = p.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        lbl_img.configure(text="Đang tải ảnh lên TCP Server...")

        def _done(res, err):
            if not win.winfo_exists():
                return
            if err:
                lbl_img.configure(text="Tải ảnh thất bại")
                messagebox.showerror("Lỗi tải ảnh", str(err), parent=win)
                return
            url = (res or {}).get("imageUrl", "")
            img_var.set(url)
            lbl_img.configure(text=f"Đã tải ảnh: {p.name}")

        run_bg(lambda: tcp.request("posts.upload_image", {"filename": p.name, "data_b64": b64}, timeout=30.0), _done)

    ttk.Button(img_row, text="🖼️ Chọn tranh mẫu", style="Secondary.TButton", command=_pick_preset).pack(side="right", padx=(4, 0))
    ttk.Button(img_row, text="📁 Tải ảnh lên", style="Secondary.TButton", command=_upload_file).pack(side="right", padx=(4, 0))
    ttk.Button(img_row, text="✕", style="Secondary.TButton", width=3, command=lambda: (img_var.set(""), lbl_img.configure(text="Ảnh minh họa: Không chọn"))).pack(side="right")

    btn_submit = ttk.Button(card, text="💾 Lưu thay đổi" if existing_post else "✨ Chia sẻ tâm sự", style="Primary.TButton")
    btn_submit.pack(anchor="e")

    def _submit():
        content = txt.get("1.0", "end").strip()
        if not content:
            messagebox.showwarning("Thiếu nội dung", "Vui lòng nhập nội dung tâm sự.", parent=win)
            return
        btn_submit.configure(state="disabled")
        payload = {
            "content": content,
            "moodTag": mood_var.get(),
            "isPrivate": priv_var.get(),
            "imageUrl": img_var.get() or None,
        }
        if existing_post:
            payload["postId"] = existing_post["id"]
            action = "posts.update"
        else:
            action = "posts.create"

        def _done(res, err):
            if not win.winfo_exists():
                return
            btn_submit.configure(state="normal")
            if err:
                show_ai_moderation_or_crisis_dialog(win, str(err), title="Không thể đăng bài")
                return
            comfort = (res or {}).get("comfortMessage")
            if comfort:
                messagebox.showinfo("💬 Lời an ủi từ Heli AI Buddy", comfort, parent=win)
            win.destroy()
            if on_saved:
                on_saved(res or {})

        run_bg(lambda: tcp.request(action, payload, timeout=30.0), _done)

    btn_submit.configure(command=_submit)
    center_window(win, 600, 560)
    win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())


def open_post_comments_dialog(
    parent: tk.Misc,
    tcp: HeliTcpClient,
    run_bg: Callable,
    post_id: str,
    current_user_id: str,
    on_changed: Optional[Callable[[], None]] = None,
) -> None:
    win = tk.Toplevel(parent)
    win.title("Chi tiết bài viết & Bình luận")
    win.configure(bg=COLORS["bg_app"])
    center_window(win, 640, 560)
    win.transient(parent)

    sf = ScrollableFrame(win)
    sf.pack(fill="both", expand=True, padx=12, pady=10)

    input_bar = make_card(win, pad=10)
    input_bar.pack(fill="x", padx=12, pady=(0, 12))
    reply_target: dict[str, Optional[str]] = {"parentId": None}
    lbl_reply = tk.Label(input_bar, text="Viết bình luận đồng cảm:", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"])
    lbl_reply.pack(anchor="w")

    row = tk.Frame(input_bar, bg=COLORS["bg_card"])
    row.pack(fill="x", pady=(4, 0))
    ent_cmt = ttk.Entry(row)
    ent_cmt.pack(side="left", fill="x", expand=True, padx=(0, 6))
    btn_send = ttk.Button(row, text="Gửi", style="Primary.TButton")
    btn_send.pack(side="left")

    def _load():
        def _done(res, err):
            if not win.winfo_exists():
                return
            if err:
                messagebox.showerror("Lỗi", str(err), parent=win)
                win.destroy()
                return
            for w in sf.inner.winfo_children():
                w.destroy()
            post = (res or {}).get("post") or {}
            comments = (res or {}).get("comments") or []

            pcard = make_card(sf.inner, pad=12)
            pcard.pack(fill="x", pady=(0, 10))
            tk.Label(pcard, text=f"{post.get('anonymousName', 'Ẩn danh')}  •  {post.get('moodTag', '')}", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")
            tk.Label(pcard, text=post.get("content", ""), bg=COLORS["bg_card"], wraplength=560, justify="left").pack(anchor="w", pady=(6, 0))

            tk.Label(sf.inner, text=f"Bình luận ({len(comments)})", bg=COLORS["bg_app"], font=FONTS["bold"]).pack(anchor="w", pady=(0, 6))
            for c in comments:
                is_reply = bool(c.get("parentId") or c.get("parent_id"))
                is_ai = bool(c.get("isAiBot") or c.get("is_ai_bot"))
                ccard = make_card(sf.inner, pad=8, bg=COLORS["primary_soft"] if is_ai else COLORS["bg_card"])
                ccard.pack(fill="x", padx=(24 if is_reply else 0, 0), pady=3)
                head = tk.Frame(ccard, bg=ccard["bg"])
                head.pack(fill="x")
                author = f"🤖 {c.get('authorName')}" if is_ai else c.get("authorName", "Ẩn danh")
                tk.Label(head, text=author, bg=ccard["bg"], font=FONTS["small_bold"]).pack(side="left")
                if not is_reply:
                    ttk.Button(
                        head,
                        text="Trả lời",
                        style="Secondary.TButton",
                        command=lambda cid=c["id"], an=c.get("authorName"): (
                            reply_target.__setitem__("parentId", cid),
                            lbl_reply.configure(text=f"Đang trả lời {an} (nhấn Gửi hoặc xóa để hủy):"),
                        ),
                    ).pack(side="right", padx=2)
                if (c.get("userId") or c.get("user_id")) == current_user_id:
                    ttk.Button(
                        head,
                        text="Xóa",
                        style="Secondary.TButton",
                        command=lambda cid=c["id"]: run_bg(lambda: tcp.request("posts.comments.delete", {"postId": post_id, "commentId": cid}), lambda _r, _e: (_load(), on_changed() if on_changed else None)),
                    ).pack(side="right", padx=2)
                tk.Label(ccard, text=c.get("content", ""), bg=ccard["bg"], wraplength=520, justify="left").pack(anchor="w", pady=(3, 0))

        run_bg(lambda: tcp.request("posts.get", {"postId": post_id}), _done)

    def _send():
        text = ent_cmt.get().strip()
        if not text:
            return
        btn_send.configure(state="disabled")

        def _done(_r, err):
            if not win.winfo_exists():
                return
            btn_send.configure(state="normal")
            if err:
                show_ai_moderation_or_crisis_dialog(win, str(err), title="Không thể gửi bình luận")
                return
            ent_cmt.delete(0, "end")
            reply_target["parentId"] = None
            lbl_reply.configure(text="Viết bình luận đồng cảm:")
            _load()
            if on_changed:
                on_changed()

        run_bg(
            lambda: tcp.request(
                "posts.comments.create",
                {"postId": post_id, "content": text, "parentId": reply_target["parentId"]},
                timeout=25.0,
            ),
            _done,
        )

    btn_send.configure(command=_send)
    ent_cmt.bind("<Return>", lambda _e: _send())
    _load()


def open_report_post_dialog(parent: tk.Misc, tcp: HeliTcpClient, run_bg: Callable, post_id: str) -> None:
    win = tk.Toplevel(parent)
    win.title("Báo cáo bài viết vi phạm")
    win.configure(bg=COLORS["bg_card"])
    win.transient(parent)
    win.grab_set()
    bind_tk_lifecycle_cleanup(win)

    tk.Label(win, text="🚨 Gửi báo cáo tới Quản trị viên Server", bg=COLORS["bg_card"], fg=COLORS["danger"], font=FONTS["h2"]).pack(anchor="w", padx=18, pady=(14, 8))
    reason_var = tk.StringVar(master=win, value=REPORT_REASONS[0])
    ttk.Combobox(win, textvariable=reason_var, values=REPORT_REASONS, state="readonly").pack(fill="x", padx=18, pady=(0, 8))
    tk.Label(win, text="Chi tiết bổ sung (tùy chọn):", bg=COLORS["bg_card"], font=FONTS["small"]).pack(anchor="w", padx=18)
    txt = tk.Text(win, height=5, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=8, pady=6)
    txt.pack(fill="both", expand=True, padx=18, pady=(4, 10))

    def _submit():
        details = txt.get("1.0", "end").strip()
        reason = reason_var.get()
        run_bg(
            lambda: tcp.request("posts.report", {"postId": post_id, "reason": reason, "details": details}),
            lambda res, err: (
                messagebox.showerror("Lỗi", str(err), parent=win)
                if err
                else (messagebox.showinfo("Đã gửi báo cáo", (res or {}).get("message", "Đã gửi."), parent=win), win.destroy())
            ),
        )

    ttk.Button(win, text="Gửi báo cáo vi phạm", style="Danger.TButton", command=_submit).pack(pady=(0, 14))
    center_window(win, 500, 340)
    win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())


def open_report_p2p_dialog(
    parent: tk.Misc,
    tcp: HeliTcpClient,
    run_bg: Callable,
    room_id: Optional[str],
    target_user_id: str,
    peer_name: str,
    messages_snapshot: list[dict[str, Any]],
    on_submitted: Optional[Callable[[dict[str, Any]], None]] = None,
) -> tk.Toplevel:
    """Open P2P chat violation report dialog attaching up to 15 recent messages from RAM."""
    evidence = [dict(m) for m in (messages_snapshot or []) if m.get("senderRole") != "sys"][-15:]

    win = tk.Toplevel(parent)
    win.title("Báo cáo vi phạm Chat 1-1 P2P")
    win.configure(bg=COLORS["bg_card"])
    win.transient(parent)
    win.grab_set()
    bind_tk_lifecycle_cleanup(win)

    tk.Label(
        win,
        text=f"🚩 Báo cáo vi phạm: {peer_name or 'Đối phương'}",
        bg=COLORS["bg_card"],
        fg=COLORS["danger"],
        font=FONTS["h2"],
    ).pack(anchor="w", padx=18, pady=(14, 4))
    tk.Label(
        win,
        text=f"Đính kèm {len(evidence)} tin nhắn gần nhất (tối đa 15) làm bằng chứng gửi Quản trị viên kiểm duyệt.",
        bg=COLORS["bg_card"],
        fg=COLORS["text_muted"],
        font=FONTS["small"],
        wraplength=460,
        justify="left",
    ).pack(anchor="w", padx=18, pady=(0, 10))

    reason_var = tk.StringVar(master=win, value=REPORT_REASONS[0])
    ttk.Combobox(win, textvariable=reason_var, values=REPORT_REASONS, state="readonly").pack(fill="x", padx=18, pady=(0, 8))
    tk.Label(win, text="Chi tiết bổ sung (tùy chọn):", bg=COLORS["bg_card"], font=FONTS["small"]).pack(anchor="w", padx=18)
    txt = tk.Text(win, height=6, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=8, pady=6)
    txt.pack(fill="both", expand=True, padx=18, pady=(4, 12))

    btn_row = tk.Frame(win, bg=COLORS["bg_card"])
    btn_row.pack(fill="x", padx=18, pady=(0, 14))
    btn_submit = ttk.Button(btn_row, text="🚩 Gửi báo cáo vi phạm", style="Danger.TButton")
    btn_submit.pack(side="right")
    ttk.Button(btn_row, text="Hủy", style="Secondary.TButton", command=win.destroy).pack(side="right", padx=(0, 8))

    def _submit():
        reason = reason_var.get().strip()
        if not reason:
            messagebox.showwarning("Thiếu lý do", "Vui lòng chọn lý do báo cáo.", parent=win)
            return
        details = txt.get("1.0", "end").strip()
        btn_submit.configure(state="disabled")
        payload = {
            "roomId": room_id or "",
            "targetUserId": target_user_id,
            "reason": reason,
            "details": details,
            "messages": evidence,
        }

        def _done(res, err):
            if not win.winfo_exists():
                return
            btn_submit.configure(state="normal")
            if err:
                messagebox.showerror("Lỗi gửi báo cáo", str(err), parent=win)
                return
            win.destroy()
            messagebox.showinfo(
                "Đã gửi báo cáo",
                (res or {}).get("message", "Báo cáo vi phạm Chat P2P đã được gửi."),
                parent=parent,
            )
            if on_submitted:
                on_submitted(res or {})

        run_bg(lambda: tcp.request("chat.p2p_report", payload), _done)

    btn_submit.configure(command=_submit)
    win._submit_report = _submit
    center_window(win, 540, 440)
    win.minsize(win.winfo_reqwidth(), win.winfo_reqheight())
    return win


def open_avatar_picker_dialog(
    parent: tk.Misc,
    tcp: HeliTcpClient,
    run_bg: Callable,
    on_picked: Callable[[str], None],
) -> None:
    win = tk.Toplevel(parent)
    win.title("Chọn Avatar ẩn danh")
    win.configure(bg=COLORS["bg_app"])
    center_window(win, 580, 460)
    win.transient(parent)
    win.grab_set()

    top = make_card(win, pad=8)
    top.pack(fill="x", padx=10, pady=(10, 0))

    def _upload():
        fpath = filedialog.askopenfilename(parent=win, title="Chọn ảnh đại diện", filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.gif")])
        if not fpath:
            return
        p = Path(fpath)
        if p.stat().st_size > 5 * 1024 * 1024:
            messagebox.showerror("Ảnh quá lớn", "Avatar tối đa 5MB.", parent=win)
            return
        raw = p.read_bytes()
        b64 = base64.b64encode(raw).decode("ascii")
        run_bg(
            lambda: tcp.request("user.avatar.upload", {"filename": p.name, "data_b64": b64}, timeout=25.0),
            lambda res, err: (
                None if not win.winfo_exists() else (
                    messagebox.showerror("Lỗi", str(err), parent=win)
                    if err
                    else (on_picked((res or {}).get("avatarUrl", "")), win.destroy())
                )
            ),
        )

    ttk.Button(top, text="📁 Tải ảnh đại diện từ máy (Upload TCP)", style="Info.TButton", command=_upload).pack(side="left")

    sf = ScrollableFrame(win)
    sf.pack(fill="both", expand=True, padx=10, pady=10)
    refs: list[Any] = []
    cache: dict[Any, Any] = {}
    win._refs = refs

    def _fetch_all():
        res = tcp.request("user.avatar.presets")
        out = []
        for av in res.get("avatars", []):
            pil_img = load_pil_image(av["url"], (64, 64), tcp_client=tcp, circle=True)
            out.append((av, pil_img))
        return out

    def _render(items, err):
        if not win.winfo_exists() or err:
            return
        for idx, (av, pil_img) in enumerate(items or []):
            r, c = divmod(idx, 3)
            card = make_card(sf.inner, pad=8)
            card.grid(row=r, column=c, padx=6, pady=6, sticky="nsew")
            ph = pil_to_photo_image(pil_img, master=win, cache_key=(av["url"], (64, 64), True), photo_cache=cache)
            if ph:
                refs.append(ph)
                tk.Label(card, image=ph, bg=COLORS["bg_card"]).pack()
            tk.Label(card, text=av["name"], bg=COLORS["bg_card"], font=FONTS["small"]).pack(pady=4)
            ttk.Button(card, text="Chọn", style="Secondary.TButton", command=lambda u=av["url"]: (on_picked(u), win.destroy())).pack()

    run_bg(_fetch_all, _render)
