import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List


class LobbyFrame(ttk.Frame):
    """Màn hình Sảnh chờ: người chơi online, thách đấu, trận đang diễn ra."""

    def __init__(
        self,
        parent: tk.Widget,
        on_refresh: Callable[[], None],
        on_challenge: Callable[[str], None],
        on_spectate: Callable[[str], None],
        on_open_history: Callable[[], None],
        on_reconnect: Callable[[], None],
        on_logout: Callable[[], None],
    ):
        super().__init__(parent, padding=12)
        self.on_refresh = on_refresh
        self.on_challenge = on_challenge
        self.on_spectate = on_spectate
        self.on_open_history = on_open_history
        self.on_reconnect = on_reconnect
        self.on_logout = on_logout

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 8))

        self.user_label = ttk.Label(header, text="Người chơi: -", font=("Segoe UI", 11, "bold"))
        self.user_label.pack(side="left")

        ttk.Button(header, text="Đăng xuất", command=self.on_logout).pack(side="right", padx=(4, 0))
        ttk.Button(header, text="Kết nối lại", command=self.on_reconnect).pack(side="right", padx=4)
        ttk.Button(header, text="Lịch sử trận đấu", command=self.on_open_history).pack(side="right", padx=4)
        ttk.Button(header, text="Làm mới", command=self.on_refresh).pack(side="right", padx=4)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left = ttk.LabelFrame(body, text="Người chơi đang Online", padding=8)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        self.players_tree = ttk.Treeview(left, columns=("username", "status"), show="headings", height=12)
        self.players_tree.heading("username", text="Tên người chơi")
        self.players_tree.heading("status", text="Trạng thái")
        self.players_tree.column("username", width=160)
        self.players_tree.column("status", width=110, anchor="center")
        self.players_tree.pack(fill="both", expand=True)

        ttk.Button(left, text="Gửi lời mời thách đấu", command=self._handle_challenge).pack(fill="x", pady=(8, 0))

        right = ttk.LabelFrame(body, text="Trận đấu đang diễn ra (Khán giả)", padding=8)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        self.rooms_tree = ttk.Treeview(right, columns=("room_id", "players", "spectators"), show="headings", height=12)
        self.rooms_tree.heading("room_id", text="Phòng")
        self.rooms_tree.heading("players", text="Hai đấu thủ")
        self.rooms_tree.heading("spectators", text="Khán giả")
        self.rooms_tree.column("room_id", width=70, anchor="center")
        self.rooms_tree.column("players", width=160)
        self.rooms_tree.column("spectators", width=70, anchor="center")
        self.rooms_tree.pack(fill="both", expand=True)

        ttk.Button(right, text="Vào xem trận đấu", command=self._handle_spectate).pack(fill="x", pady=(8, 0))

        self.status_var = tk.StringVar(value="Trạng thái: Đã kết nối")
        self.status_label = tk.Label(self, textvariable=self.status_var, font=("Segoe UI", 9, "bold"), anchor="w", fg="#1B8A3D")
        self.status_label.pack(fill="x", pady=(8, 0))

    def set_username(self, username: str) -> None:
        self.user_label.config(text=f"Người chơi: {username}")

    def update_players(self, players: List[Dict[str, Any]], my_username: str) -> None:
        for item in self.players_tree.get_children():
            self.players_tree.delete(item)
        for p in players:
            name = p.get("username", "")
            status = p.get("status", "Rảnh")
            display_name = f"{name} (Bạn)" if name == my_username else name
            self.players_tree.insert("", "end", iid=name, values=(display_name, status))

    def update_rooms(self, rooms: List[Dict[str, Any]]) -> None:
        for item in self.rooms_tree.get_children():
            self.rooms_tree.delete(item)
        for r in rooms:
            room_id = str(r.get("room_id", ""))
            p1 = r.get("player1", "?")
            p2 = r.get("player2", "?")
            spec = r.get("spectators", 0)
            self.rooms_tree.insert("", "end", iid=room_id, values=(room_id, f"{p1} vs {p2}", spec))

    def _handle_challenge(self) -> None:
        selected = self.players_tree.selection()
        if not selected:
            self.set_status("failed", "Hãy chọn một người chơi để thách đấu.")
            return
        target = selected[0]
        self.on_challenge(target)

    def _handle_spectate(self) -> None:
        selected = self.rooms_tree.selection()
        if not selected:
            self.set_status("failed", "Hãy chọn một phòng đang diễn ra để vào xem.")
            return
        room_id = selected[0]
        self.on_spectate(room_id)

    def set_status(self, state: str, message: str) -> None:
        colors = {
            "connected": "#1B8A3D",
            "processing": "#0066CC",
            "success": "#1B8A3D",
            "failed": "#C62828",
        }
        prefix = {
            "connected": "Kết nối",
            "processing": "Đang xử lý",
            "success": "Thành công",
            "failed": "Thất bại",
        }.get(state, "Trạng thái")
        self.status_var.set(f"{prefix}: {message}")
        self.status_label.config(fg=colors.get(state, "#333333"))