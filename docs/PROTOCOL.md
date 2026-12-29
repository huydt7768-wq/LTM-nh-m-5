# Protocol UDM_16

## Mô hình
Client–Server qua TCP. Server giữ toàn bộ trạng thái và quyết định luật; Client chỉ gửi yêu cầu và hiển thị.

## Gói tin
`[4 byte độ dài N, unsigned big-endian][N byte JSON UTF-8]`, 1 ≤ N ≤ max_message_bytes.

```json
{"type": "MOVE", "request_id": "a1", "timestamp": 1766650000.0, "data": {"room_id": "r1", "row": 7, "col": 7}}
```

Bảng lệnh và trường `data`: xem `Code/Shared/protocol.py` (phần nghiệp vụ là đề xuất, nhóm cần chốt).

## Vòng đời kết nối
1. Thiết lập: Client connect, Server gửi `WELCOME`, Client gửi `LOGIN` hoặc `RECONNECT`.
2. Duy trì: nếu Server không nhận gói đủ nào trong `heartbeat_interval`, Server gửi `PING`; Client phải trả `PONG`.
3. Kết thúc: Client đóng socket, quá `heartbeat_timeout`, gói dở dang quá `frame_timeout`, hoặc độ dài gói sai.

## Lỗi
`ERROR {code, message}`. JSON/message sai: giữ kết nối. `BAD_FRAME`: đóng kết nối.
