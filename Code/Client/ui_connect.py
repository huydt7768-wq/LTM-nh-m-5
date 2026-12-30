import tkinter as tk
from tkinter import ttk
from typing import Callable


class ConnectFrame(ttk.Frame):
    """Màn hình cấu hình IP/Port, kết nối Server và đăng nhập giả lập."""

    def __init__(
        self,
        parent: tk.Widget,
        default_host: str,
        default_port: int,
        on_connect_login: Callable[[str, int, str], None],
    ):
        super().__init__(parent, padding=24)
        self.on_connect_login = on_connect_login

        ttk.Label(
            self,
            text="GAME CARO TRỰC TUYẾN (UDM_16)",
            font=("Segoe UI", 16, "bold"),
        ).pack(pady=(10, 4))
        ttk.Label(
            self,
            text="Đăng nhập giả lập & Kết nối máy chủ TCP",
            font=("Segoe UI", 10),
        ).pack(pady=(0, 20))

        form = ttk.LabelFrame(self, text="Thông tin kết nối", padding=16)
        form.pack(fill="x", padx=40)

        ttk.Label(form, text="IP Server:").grid(row=0, column=0, sticky="w", pady=6)
        self.host_var = tk.StringVar(value=default_host)
        ttk.Entry(form, textvariable=self.host_var, width=28).grid(row=0, column=1, sticky="ew", padx=(10, 0), pady=6)

        ttk.Label(form, text="Port:").grid(row=1, column=0, sticky="w", pady=6)
        self.port_var = tk.StringVar(value=str(default_port))
        ttk.Entry(form, textvariable=self.port_var, width=28).grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=6)

        ttk.Label(form, text="Tên người chơi:").grid(row=2, column=0, sticky="w", pady=6)
        self.username_var = tk.StringVar()
        username_entry = ttk.Entry(form, textvariable=self.username_var, width=28)
        username_entry.grid(row=2, column=1, sticky="ew", padx=(10, 0), pady=6)
        username_entry.focus_set()

        form.columnconfigure(1, weight=1)

        self.btn_connect = ttk.Button(self, text="Kết nối & Vào Sảnh", command=self._handle_submit)
        self.btn_connect.pack(pady=16, ipadx=14, ipady=4)

        self.status_var = tk.StringVar(value="Trạng thái: Chưa kết nối")
        self.status_label = tk.Label(
            self,
            textvariable=self.status_var,
            font=("Segoe UI", 9, "bold"),
            fg="#555555",
            wraplength=420,
        )
        self.status_label.pack(pady=(4, 0))

    def _handle_submit(self) -> None:
        host = self.host_var.get().strip()
        port_str = self.port_var.get().strip()
        username = self.username_var.get().strip()

        if not host:
            self.set_status("failed", "Vui lòng nhập địa chỉ IP Server.")
            return
        try:
            port = int(port_str)
            if not (1 <= port <= 65535):
                raise ValueError()
        except ValueError:
            self.set_status("failed", "Port phải là số nguyên từ 1 đến 65535.")
            return
        if not username or len(username) < 2:
            self.set_status("failed", "Tên người chơi phải có ít nhất 2 ký tự.")
            return

        self.btn_connect.config(state="disabled")
        self.set_status("processing", f"Đang kết nối tới {host}:{port}...")
        self.on_connect_login(host, port, username)

    def set_status(self, state: str, message: str) -> None:
        colors = {
            "idle": "#555555",
            "processing": "#0066CC",
            "success": "#1B8A3D",
            "failed": "#C62828",
        }
        prefix = {
            "idle": "Trạng thái",
            "processing": "Đang xử lý",
            "success": "Thành công",
            "failed": "Thất bại",
        }.get(state, "Trạng thái")

        self.status_var.set(f"{prefix}: {message}")
        self.status_label.config(fg=colors.get(state, "#555555"))

        if state in ("idle", "failed", "success"):
            self.btn_connect.config(state="normal")