from enum import Enum

BOARD_SIZE = 15
WIN_LENGTH = 5

PLAYER_X = "X"
PLAYER_O = "O"
EMPTY = "."

# Bốn hướng cần kiểm tra: ngang, dọc, chéo chính, chéo phụ
_DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


class MoveError(ValueError):
    """Nước đi không hợp lệ. Thông điệp có thể gửi thẳng cho client."""


class GameStatus(str, Enum):
    ONGOING = "ongoing"
    WIN = "win"
    DRAW = "draw"


class CaroBoard:
    def __init__(self, size: int = BOARD_SIZE, win_length: int = WIN_LENGTH):
        if win_length > size:
            raise ValueError("Độ dài chiến thắng không được lớn hơn kích thước bàn")
        self.size = size
        self.win_length = win_length
        self._cells = [[EMPTY] * size for _ in range(size)]
        self.move_count = 0
        self.winner = None      # PLAYER_X, PLAYER_O, hoặc None khi chưa có ai thắng
        self.last_move = None   # (row, col, symbol) của nước đi gần nhất

    @property
    def is_finished(self) -> bool:
        return self.winner is not None or self.move_count == self.size * self.size

    def rows(self) -> list[str]:
        """Bàn cờ dạng danh sách chuỗi, ví dụ ['X..', '.O.', ...], dễ gửi qua mạng."""
        return ["".join(row) for row in self._cells]

    def validate_move(self, row: int, col: int, symbol: str) -> None:
        """Ném MoveError nếu nước đi không hợp lệ. Không thay đổi bàn cờ."""
        if self.is_finished:
            raise MoveError("Ván cờ đã kết thúc")
        if symbol not in (PLAYER_X, PLAYER_O):
            raise MoveError("Ký hiệu người chơi không hợp lệ")
        if not isinstance(row, int) or not isinstance(col, int):
            raise MoveError("Tọa độ phải là số nguyên")
        if not (0 <= row < self.size and 0 <= col < self.size):
            raise MoveError("Nước đi nằm ngoài bàn cờ")
        if self._cells[row][col] != EMPTY:
            raise MoveError("Ô này đã có quân cờ")

    def place(self, row: int, col: int, symbol: str) -> GameStatus:
        """Đặt quân sau khi kiểm tra hợp lệ và trả về trạng thái ván đấu."""
        self.validate_move(row, col, symbol)
        self._cells[row][col] = symbol
        self.move_count += 1
        self.last_move = (row, col, symbol)

        if self._forms_line(row, col, symbol):
            self.winner = symbol
            return GameStatus.WIN
        if self.move_count == self.size * self.size:
            return GameStatus.DRAW
        return GameStatus.ONGOING

    def _forms_line(self, row: int, col: int, symbol: str) -> bool:
        """Quân vừa đặt có tạo dãy đủ win_length quân liên tiếp không."""
        for dr, dc in _DIRECTIONS:
            total = (
                1
                + self._count(row, col, dr, dc, symbol)
                + self._count(row, col, -dr, -dc, symbol)
            )
            if total >= self.win_length:
                return True
        return False

    def _count(self, row: int, col: int, dr: int, dc: int, symbol: str) -> int:
        """Đếm quân cùng ký hiệu liên tiếp theo một hướng, không tính ô xuất phát."""
        n = 0
        r, c = row + dr, col + dc
        while 0 <= r < self.size and 0 <= c < self.size and self._cells[r][c] == symbol:
            n += 1
            r += dr
            c += dc
        return n
