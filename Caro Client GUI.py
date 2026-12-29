
import tkinter as tk
from tkinter import messagebox

BOARD_SIZE = 15
CELL_SIZE = 35


class CaroClient:
    def __init__(self, root):
        self.root = root
        self.root.title("UDM_16 - Caro Client")
        self.root.geometry("750x680")
        self.root.resizable(False, False)

        self.board = [
            [" " for _ in range(BOARD_SIZE)]
            for _ in range(BOARD_SIZE)
        ]

        self.current_player = "X"
        self.game_over = False
        self.mode = tk.StringVar(value="Player")

        self.create_interface()
        self.draw_board()

    def create_interface(self):
        title = tk.Label(
            self.root,
            text="CARO GAME - CLIENT",
            font=("Arial", 22, "bold")
        )
        title.pack(pady=10)

        control_frame = tk.Frame(self.root)
        control_frame.pack(pady=5)

        tk.Label(
            control_frame,
            text="Chế độ:"
        ).pack(side=tk.LEFT, padx=5)

        tk.Radiobutton(
            control_frame,
            text="Chơi",
            variable=self.mode,
            value="Player",
            command=self.change_mode
        ).pack(side=tk.LEFT)

        tk.Radiobutton(
            control_frame,
            text="Xem",
            variable=self.mode,
            value="Viewer",
            command=self.change_mode
        ).pack(side=tk.LEFT)

        self.status = tk.Label(
            self.root,
            text="Lượt hiện tại: X",
            font=("Arial", 13, "bold")
        )
        self.status.pack(pady=5)

        self.canvas = tk.Canvas(
            self.root,
            width=BOARD_SIZE * CELL_SIZE,
            height=BOARD_SIZE * CELL_SIZE,
            bg="#F5DEB3"
        )
        self.canvas.pack(pady=10)
        self.canvas.bind("<Button-1>", self.handle_click)

        button_frame = tk.Frame(self.root)
        button_frame.pack(pady=10)

        tk.Button(
            button_frame,
            text="Ván mới",
            width=15,
            command=self.new_game
        ).pack(side=tk.LEFT, padx=10)

        tk.Button(
            button_frame,
            text="Thoát",
            width=15,
            command=self.root.destroy
        ).pack(side=tk.LEFT, padx=10)

    def draw_board(self):
        self.canvas.delete("all")

        for i in range(BOARD_SIZE):
            position = i * CELL_SIZE + CELL_SIZE // 2

            self.canvas.create_line(
                position,
                CELL_SIZE // 2,
                position,
                BOARD_SIZE * CELL_SIZE - CELL_SIZE // 2
            )

            self.canvas.create_line(
                CELL_SIZE // 2,
                position,
                BOARD_SIZE * CELL_SIZE - CELL_SIZE // 2,
                position
            )

        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                value = self.board[row][col]

                if value != " ":
                    self.draw_symbol(row, col, value)

    def draw_symbol(self, row, col, symbol):
        x = col * CELL_SIZE + CELL_SIZE // 2
        y = row * CELL_SIZE + CELL_SIZE // 2

        color = "blue" if symbol == "X" else "red"

        self.canvas.create_text(
            x,
            y,
            text=symbol,
            font=("Arial", 20, "bold"),
            fill=color
        )

    def handle_click(self, event):
        if self.game_over:
            return

        if self.mode.get() == "Viewer":
            return

        col = event.x // CELL_SIZE
        row = event.y // CELL_SIZE

        if row >= BOARD_SIZE or col >= BOARD_SIZE:
            return

        if self.board[row][col] != " ":
            return

        self.board[row][col] = self.current_player
        self.draw_symbol(row, col, self.current_player)

        if self.check_winner(row, col):
            self.status.config(
                text=f"Người chơi {self.current_player} chiến thắng!"
            )
            messagebox.showinfo(
                "Kết thúc",
                f"Người chơi {self.current_player} chiến thắng!"
            )
            self.game_over = True
            return

        self.current_player = (
            "O" if self.current_player == "X" else "X"
        )

        self.status.config(
            text=f"Lượt hiện tại: {self.current_player}"
        )

    def check_winner(self, row, col):
        player = self.board[row][col]

        directions = [
            (0, 1),
            (1, 0),
            (1, 1),
            (1, -1)
        ]

        for dr, dc in directions:
            count = 1

            for direction in (1, -1):
                r = row + dr * direction
                c = col + dc * direction

                while (
                    0 <= r < BOARD_SIZE
                    and 0 <= c < BOARD_SIZE
                    and self.board[r][c] == player
                ):
                    count += 1
                    r += dr * direction
                    c += dc * direction

            if count >= 5:
                return True

        return False

    def change_mode(self):
        if self.mode.get() == "Viewer":
            self.status.config(text="Chế độ xem trận đấu")
        else:
            self.status.config(
                text=f"Lượt hiện tại: {self.current_player}"
            )

    def new_game(self):
        self.board = [
            [" " for _ in range(BOARD_SIZE)]
            for _ in range(BOARD_SIZE)
        ]

        self.current_player = "X"
        self.game_over = False

        self.status.config(text="Lượt hiện tại: X")
        self.draw_board()


if __name__ == "__main__":
    root = tk.Tk()
    app = CaroClient(root)
    root.mainloop()
