import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List


class HistoryFrame(ttk.Frame):
    """Màn hình hiển thị lịch sử và kết quả các trận đấu."""

    def __init__(
        self,
        parent: tk.Widget,
        on_refresh: Callable[[], None],
        on_back: Callable[[], None],
    ):
        super().__init__(parent, padding=12)
        self.on_refresh = on_refresh
        self.on_back = on_back

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 8))

        ttk.Label(header, text="LỊCH SỬ & KẾT QUẢ TRẬN ĐẤU", font=("Segoe UI", 12, "bold")).pack(side="left")
        ttk.Button(header, text="Quay lại Sảnh", command=self.on_back).pack(side="right", padx=(4, 0))
        ttk.Button(header, text="Tải lại", command=self.on_refresh).pack(side="right", padx=4)

        columns = ("match_id", "player1", "player2", "winner", "reason", "ended_at")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", height=15)
        self.tree.heading("match_id", text="Mã trận")
        self.tree.heading("player1", text="Người chơi X")
        self.tree.heading("player2", text="Người chơi O")
        self.tree.heading("winner", text="Người thắng")
        self.tree.heading("reason", text="Lý do kết thúc")
        self.tree.heading("ended_at", text="Thời gian")

        self.tree.column("match_id", width=70, anchor="center")
        self.tree.column("player1", width=110)
        self.tree.column("player2", width=110)
        self.tree.column("winner", width=110, anchor="center")
        self.tree.column("reason", width=120, anchor="center")
        self.tree.column("ended_at", width=130, anchor="center")

        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.status_var = tk.StringVar(value="")
        ttk.Label(self, textvariable=self.status_var, font=("Segoe UI", 9)).pack(fill="x", pady=(6, 0))

    def update_history(self, records: List[Dict[str, Any]]) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for r in records:
            self.tree.insert(
                "",
                "end",
                values=(
                    r.get("match_id", ""),
                    r.get("player1", ""),
                    r.get("player2", ""),
                    r.get("winner", "Hòa"),
                    r.get("reason", ""),
                    r.get("ended_at", ""),
                ),
            )
        self.status_var.set(f"Tổng số trận đã lưu: {len(records)}")