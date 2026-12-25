
import tkinter as tk
from tkinter import messagebox, simpledialog

# ==============================
# CẤU HÌNH GAME
# ==============================

BOARD_SIZE = 15
CELL_SIZE = 35
MARGIN = 25
TIME_LIMIT = 30

# ==============================
# LỚP GAME CARO
# ==============================

class CaroGame:

    def __init__(self, root):

        self.root = root
        self.root.title("CARO ONLINE - Multiplayer")
        self.root.geometry("1100x850")
        self.root.resizable(False, False)
        self.root.configure(bg="#172337")

        self.board = [
            [""] * BOARD_SIZE
            for _ in range(BOARD_SIZE)
        ]

        self.current_player = "X"
        self.game_over = False
        self.time_left = TIME_LIMIT
        self.mode = tk.StringVar(value="Người chơi")
        self.room = "Chưa tham gia phòng"
        self.connected = True

        self.create_interface()
        self.draw_board()
        self.update_timer()

    # ==============================
    # TẠO GIAO DIỆN
    # ==============================

    def create_interface(self):

        title = tk.Label(
            self.root,
            text="CARO ONLINE",
            font=("Arial", 24, "bold"),
            bg="#172337",
            fg="white"
        )
        title.pack(pady=15)

        main_frame = tk.Frame(
            self.root,
            bg="#172337"
        )
        main_frame.pack()

        # KHU VỰC BÀN CỜ

        board_frame = tk.Frame(
            main_frame,
            bg="#E8D5AE",
            padx=10,
            pady=10
        )
        board_frame.grid(row=0, column=0, padx=15)

        canvas_size = (
            MARGIN * 2 + CELL_SIZE * (BOARD_SIZE - 1)
        )

        self.canvas = tk.Canvas(
            board_frame,
            width=canvas_size,
            height=canvas_size,
            bg="#F5E6C8",
            highlightthickness=0
        )

        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.handle_click)

        # KHU VỰC THÔNG TIN

        info_frame = tk.Frame(
            main_frame,
            bg="#22354D",
            width=300,
            height=550
        )
        info_frame.grid(row=0, column=1, padx=15, sticky="n")
        info_frame.grid_propagate(False)

        tk.Label(
            info_frame,
            text="THÔNG TIN TRẬN ĐẤU",
            font=("Arial", 16, "bold"),
            bg="#22354D",
            fg="white"
        ).pack(pady=15)

        self.player_x = tk.Label(
            info_frame,
            text="Người chơi X",
            font=("Arial", 13, "bold"),
            bg="#22354D",
            fg="#42A5F5"
        )
        self.player_x.pack(pady=8)

        self.player_o = tk.Label(
            info_frame,
            text="Người chơi O",
            font=("Arial", 13, "bold"),
            bg="#22354D",
            fg="#FF7043"
        )
        self.player_o.pack(pady=8)

        self.turn_label = tk.Label(
            info_frame,
            text="Đang đến lượt: X",
            font=("Arial", 14, "bold"),
            bg="#22354D",
            fg="#FFFFFF"
        )
        self.turn_label.pack(pady=15)

        self.timer_label = tk.Label(
            info_frame,
            text="30 giây",
            font=("Arial", 24, "bold"),
            bg="#22354D",
            fg="#66BB6A"
        )
        self.timer_label.pack(pady=10)

        self.status_label = tk.Label(
            info_frame,
            text="Trạng thái: Đang chơi",
            font=("Arial", 11),
            bg="#22354D",
            fg="white"
        )
        self.status_label.pack(pady=10)

        self.room_label = tk.Label(
            info_frame,
            text=self.room,
            font=("Arial", 10),
            bg="#22354D",
            fg="#FFD54F"
        )
        self.room_label.pack(pady=5)

        self.connection_label = tk.Label(
            info_frame,
            text="Server: Đã kết nối (Demo)",
            font=("Arial", 10),
            bg="#22354D",
            fg="#66BB6A"
        )
        self.connection_label.pack(pady=5)

        # CHẾ ĐỘ NGƯỜI CHƠI / KHÁN GIẢ

        tk.Label(
            info_frame,
            text="Chọn chế độ:",
            font=("Arial", 11),
            bg="#22354D",
            fg="white"
        ).pack(pady=8)

        mode_menu = tk.OptionMenu(
            info_frame,
            self.mode,
            "Người chơi",
            "Khán giả",
            command=self.change_mode
        )
        mode_menu.pack()

        # CÁC NÚT CHỨC NĂNG

        buttons = [
            ("Tạo phòng", self.create_room),
            ("Tham gia phòng", self.join_room),
            ("Chơi lại", self.restart_game),
            ("Đầu hàng", self.surrender),
            ("Mô phỏng mất kết nối", self.disconnect),
            ("Reconnect", self.reconnect),
            ("Rời phòng", self.leave_room)
        ]

        for text, command in buttons:

            tk.Button(
                info_frame,
                text=text,
                font=("Arial", 10, "bold"),
                width=23,
                command=command,
                bg="#355C7D",
                fg="white",
                activebackground="#4F7899",
                activeforeground="white"
            ).pack(pady=5)

    # ==============================
    # VẼ BÀN CỜ
    # ==============================

    def draw_board(self):

        self.canvas.delete("all")

        for i in range(BOARD_SIZE):

            x = MARGIN + i * CELL_SIZE
            y = MARGIN + i * CELL_SIZE

            self.canvas.create_line(
                x, MARGIN,
                x, MARGIN + (BOARD_SIZE - 1) * CELL_SIZE,
                fill="#8B7355"
            )

            self.canvas.create_line(
                MARGIN, y,
                MARGIN + (BOARD_SIZE - 1) * CELL_SIZE, y,
                fill="#8B7355"
            )

        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):

                value = self.board[row][col]

                if value:
                    self.draw_mark(row, col, value)

    # ==============================
    # VẼ QUÂN X VÀ O
    # ==============================

    def draw_mark(self, row, col, player):

        x = MARGIN + col * CELL_SIZE
        y = MARGIN + row * CELL_SIZE

        color = "#1976D2" if player == "X" else "#E53935"

        self.canvas.create_text(
            x, y,
            text=player,
            font=("Arial", 22, "bold"),
            fill=color
        )

    # ==============================
    # XỬ LÝ NHẤN CHUỘT
    # ==============================

    def handle_click(self, event):

        if self.game_over:
            return

        if self.mode.get() == "Khán giả":
            messagebox.showinfo(
                "Thông báo",
                "Khán giả chỉ được xem, không được đánh cờ!"
            )
            return

        col = round((event.x - MARGIN) / CELL_SIZE)
        row = round((event.y - MARGIN) / CELL_SIZE)

        if not (0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE):
            return

        if self.board[row][col] != "":
            return

        self.board[row][col] = self.current_player

        self.draw_mark(row, col, self.current_player)

        if self.check_win(row, col):

            self.game_over = True

            messagebox.showinfo(
                "Kết thúc",
                f"Người chơi {self.current_player} chiến thắng!"
            )

            self.status_label.config(
                text="Trạng thái: Đã kết thúc"
            )
            return

        if all(cell != "" for line in self.board for cell in line):

            self.game_over = True

            messagebox.showinfo(
                "Kết thúc",
                "Trận đấu hòa!"
            )
            return

        self.current_player = (
            "O" if self.current_player == "X" else "X"
        )

        self.turn_label.config(
            text=f"Đang đến lượt: {self.current_player}"
        )

        self.time_left = TIME_LIMIT

    # ==============================
    # KIỂM TRA THẮNG
    # ==============================

    def check_win(self, row, col):

        player = self.current_player

        directions = [
            (0, 1),
            (1, 0),
            (1, 1),
            (1, -1)
        ]

        for dr, dc in directions:

            count = 1

            for sign in (1, -1):

                r = row + dr * sign
                c = col + dc * sign

                while (
                    0 <= r < BOARD_SIZE
                    and 0 <= c < BOARD_SIZE
                    and self.board[r][c] == player
                ):

                    count += 1
                    r += dr * sign
                    c += dc * sign

            if count >= 5:
                return True

        return False

    # ==============================
    # ĐỒNG HỒ ĐẾM NGƯỢC
    # ==============================

    def update_timer(self):

        if not self.game_over:

            self.timer_label.config(
                text=f"{self.time_left} giây"
            )

            if self.time_left <= 0:

                self.current_player = (
                    "O" if self.current_player == "X" else "X"
                )

                self.turn_label.config(
                    text=f"Đang đến lượt: {self.current_player}"
                )

                self.time_left = TIME_LIMIT

            else:
                self.time_left -= 1

        self.root.after(1000, self.update_timer)

    # ==============================
    # THAY ĐỔI CHẾ ĐỘ CHƠI
    # ==============================

    def change_mode(self, selected_mode):

        if selected_mode == "Khán giả":

            self.status_label.config(
                text="Chế độ: Đang xem trận đấu"
            )

            messagebox.showinfo(
                "Chế độ Khán giả",
                "Bạn chỉ được xem, không được đánh cờ!"
            )

        else:

            self.status_label.config(
                text="Chế độ: Người chơi"
            )

    # ==============================
    # TẠO PHÒNG
    # ==============================

    def create_room(self):

        self.room = "Phòng: CARO001"
        self.room_label.config(text=self.room)

        messagebox.showinfo(
            "Tạo phòng",
            "Đã tạo phòng CARO001 (Demo)"
        )

    # ==============================
    # THAM GIA PHÒNG
    # ==============================

    def join_room(self):

        room_id = simpledialog.askstring(
            "Tham gia phòng",
            "Nhập mã phòng:"
        )

        if room_id:

            self.room = f"Phòng: {room_id}"
            self.room_label.config(text=self.room)

            messagebox.showinfo(
                "Thông báo",
                "Đã tham gia phòng (Demo)"
            )

    # ==============================
    # CHƠI LẠI
    # ==============================

    def restart_game(self):

        self.board = [
            [""] * BOARD_SIZE
            for _ in range(BOARD_SIZE)
        ]

        self.current_player = "X"
        self.game_over = False
        self.time_left = TIME_LIMIT

        self.turn_label.config(
            text="Đang đến lượt: X"
        )

        self.status_label.config(
            text="Trạng thái: Đang chơi"
        )

        self.draw_board()

    # ==============================
    # ĐẦU HÀNG
    # ==============================

    def surrender(self):

        if self.game_over:
            return

        messagebox.showinfo(
            "Đầu hàng",
            f"Người chơi {self.current_player} đã đầu hàng!"
        )

        self.game_over = True

        self.status_label.config(
            text="Trạng thái: Đã kết thúc"
        )

    # ==============================
    # MẤT KẾT NỐI
    # ==============================

    def disconnect(self):

        self.connected = False

        self.connection_label.config(
            text="Đối thủ mất kết nối!",
            fg="#FF5252"
        )

        self.status_label.config(
            text="Đang chờ Reconnect..."
        )

    # ==============================
    # KẾT NỐI LẠI
    # ==============================

    def reconnect(self):

        self.connected = True

        self.connection_label.config(
            text="Server: Đã kết nối (Demo)",
            fg="#66BB6A"
        )

        self.status_label.config(
            text="Trạng thái: Đang chơi"
        )

    # ==============================
    # RỜI PHÒNG
    # ==============================

    def leave_room(self):

        confirm = messagebox.askyesno(
            "Rời phòng",
            "Bạn có chắc muốn rời phòng không?"
        )

        if confirm:

            self.room = "Chưa tham gia phòng"

            self.room_label.config(
                text=self.room
            )

            self.restart_game()


# ==============================
# CHẠY CHƯƠNG TRÌNH
# ==============================

if __name__ == "__main__":

    root = tk.Tk()

    game = CaroGame(root)

    root.mainloop()
