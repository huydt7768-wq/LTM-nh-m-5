import queue
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict

from client_config import ClientConfig
from network_client import NetworkClient
from ui_connect import ConnectFrame
from ui_history import HistoryFrame
from ui_lobby import LobbyFrame


class CaroClientApp(tk.Tk):
    """Ứng dụng Desktop GUI chính cho Client Game Caro (UDM_16)."""

    POLL_INTERVAL_MS = 100

    def __init__(self):
        super().__init__()
        self.title("Game Caro Trực Tuyến — Client (UDM_16)")
        self.geometry("760x480")
        self.minsize(680, 420)

        self.config_data = ClientConfig.load()
        self.net = NetworkClient(self.config_data)
        self.pending_username: str = ""
        self.username: str = ""

        self.container = tk.Frame(self)
        self.container.pack(fill="both", expand=True)

        self.connect_frame = ConnectFrame(
            self.container,
            default_host=self.config_data.host,
            default_port=self.config_data.port,
            on_connect_login=self._on_connect_login,
        )
        self.lobby_frame = LobbyFrame(
            self.container,
            on_refresh=self._request_lobby_data,
            on_challenge=self._send_challenge,
            on_spectate=self._join_spectate,
            on_open_history=self._open_history,
            on_reconnect=self._on_reconnect_click,
            on_logout=self._on_logout,
        )
        self.history_frame = HistoryFrame(
            self.container,
            on_refresh=self._request_history,
            on_back=lambda: self._show_frame(self.lobby_frame),
        )

        self._show_frame(self.connect_frame)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(self.POLL_INTERVAL_MS, self._poll_network_events)

    def _show_frame(self, frame: tk.Widget) -> None:
        for child in self.container.winfo_children():
            child.pack_forget()
        frame.pack(fill="both", expand=True)

    def _on_connect_login(self, host: str, port: int, username: str) -> None:
        self.config_data.host = host
        self.config_data.port = port
        self.config_data.save()
        self.pending_username = username
        self.net.connect(host, port)

    def _request_lobby_data(self) -> None:
        self.lobby_frame.set_status("processing", "Đang tải danh sách sảnh chờ...")
        self.net.send_message({"type": "LIST_PLAYERS"})
        self.net.send_message({"type": "LIST_ROOMS"})

    def _send_challenge(self, target_username: str) -> None:
        if target_username == self.username:
            self.lobby_frame.set_status("failed", "Không thể tự thách đấu chính mình.")
            return
        self.lobby_frame.set_status("processing", f"Đang gửi lời mời thách đấu tới {target_username}...")
        self.net.send_message({"type": "CHALLENGE_SEND", "to": target_username})

    def _join_spectate(self, room_id: str) -> None:
        self.lobby_frame.set_status("processing", f"Đang vào xem phòng {room_id}...")
        self.net.send_message({"type": "SPECTATE_JOIN", "room_id": room_id})

    def _open_history(self) -> None:
        self._show_frame(self.history_frame)
        self._request_history()

    def _request_history(self) -> None:
        self.net.send_message({"type": "GET_HISTORY"})

    def _on_reconnect_click(self) -> None:
        self.lobby_frame.set_status("processing", "Đang kết nối lại Server...")
        self.net.reconnect()

    def _on_logout(self) -> None:
        self.net.send_message({"type": "LOGOUT"})
        self.net.disconnect(silent=True)
        self.username = ""
        self.net.username = None
        self.net.session_token = None
        self.connect_frame.set_status("idle", "Đã đăng xuất.")
        self._show_frame(self.connect_frame)

    def _on_close(self) -> None:
        self.net.disconnect(silent=True)
        self.destroy()

    def _poll_network_events(self) -> None:
        try:
            while True:
                event = self.net.incoming_queue.get_nowait()
                self._handle_network_event(event)
        except queue.Empty:
            pass
        finally:
            self.after(self.POLL_INTERVAL_MS, self._poll_network_events)

    def _handle_network_event(self, event: Dict[str, Any]) -> None:
        etype = event.get("_event")

        if etype == "status":
            state = event.get("state", "processing")
            msg = event.get("message", "")
            self.connect_frame.set_status(state, msg)
            self.lobby_frame.set_status(state, msg)

        elif etype == "connected":
            self.connect_frame.set_status("processing", "Đã kết nối TCP, đang đăng nhập...")
            self.net.send_message({"type": "LOGIN", "username": self.pending_username})

        elif etype == "reconnected":
            self.lobby_frame.set_status("success", "Đã kết nối lại Server thành công.")
            self._request_lobby_data()

        elif etype == "disconnected":
            reason = event.get("reason", "Mất kết nối")
            self.connect_frame.set_status("failed", reason)
            self.lobby_frame.set_status("failed", f"Mất kết nối: {reason}")

        elif etype == "error":
            msg = event.get("message", "Lỗi mạng không xác định.")
            self.connect_frame.set_status("failed", msg)
            self.lobby_frame.set_status("failed", msg)

        elif etype == "message":
            self._handle_server_message(event.get("data", {}))

    def _handle_server_message(self, msg: Dict[str, Any]) -> None:
        mtype = msg.get("type", "")

        if mtype == "LOGIN_OK":
            self.username = msg.get("username", self.pending_username)
            self.net.username = self.username
            self.net.session_token = msg.get("token")
            self.lobby_frame.set_username(self.username)
            self.lobby_frame.set_status("success", f"Đăng nhập thành công ({self.username}).")
            self._show_frame(self.lobby_frame)
            self._request_lobby_data()

        elif mtype == "LOGIN_FAIL" or mtype == "ERROR":
            err_msg = msg.get("message", "Yêu cầu bị từ chối.")
            self.connect_frame.set_status("failed", err_msg)
            self.lobby_frame.set_status("failed", err_msg)

        elif mtype == "PLAYER_LIST":
            players = msg.get("players", [])
            self.lobby_frame.update_players(players, self.username)
            self.lobby_frame.set_status("connected", f"Có {len(players)} người chơi online.")

        elif mtype == "ROOM_LIST":
            rooms = msg.get("rooms", [])
            self.lobby_frame.update_rooms(rooms)

        elif mtype == "CHALLENGE_INCOMING":
            challenger = msg.get("from", "Ai đó")
            invite_id = msg.get("invite_id")
            accepted = messagebox.askyesno(
                "Lời mời thách đấu",
                f"Người chơi '{challenger}' muốn thách đấu Caro với bạn.\nBạn có đồng ý không?",
            )
            self.net.send_message(
                {
                    "type": "CHALLENGE_RESPONSE",
                    "invite_id": invite_id,
                    "from": challenger,
                    "accepted": accepted,
                }
            )

        elif mtype == "CHALLENGE_DECLINED":
            target = msg.get("from", "")
            self.lobby_frame.set_status("failed", f"{target} đã từ chối lời mời thách đấu.")

        elif mtype == "MATCH_START":
            room_id = msg.get("room_id")
            self.lobby_frame.set_status("success", f"Bắt đầu trận đấu tại phòng {room_id}!")
            messagebox.showinfo(
                "Vào trận đấu",
                f"Phòng {room_id} đã sẵn sàng!\n(Gắn màn hình ui_board.py của Thanh Huy tại đây.)",
            )

        elif mtype == "SPECTATE_STATE":
            room_id = msg.get("room_id")
            self.lobby_frame.set_status("success", f"Đang xem phòng {room_id} (chế độ khán giả).")

        elif mtype == "HISTORY_DATA":
            records = msg.get("records", [])
            self.history_frame.update_history(records)


if __name__ == "__main__":
    app = CaroClientApp()
    app.mainloop()