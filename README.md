# Minimax Chess Engine — Pro AI Edition

Ứng dụng cờ vua viết bằng Python & Pygame với lõi luật cờ chuẩn FIDE 100%, bộ máy AI **Negamax + Alpha-Beta + PVS + Null Move Pruning + Quiescence Search + Transposition Table + Opening Book**, và giao diện đa luồng mượt mà 60 FPS.

## Tính năng nổi bật

### 1. Lõi luật cờ vua chuẩn FIDE (`chess_engine/`)
- Sinh nước đi hợp lệ đã kiểm chứng 100% qua bộ **Perft chuẩn FIDE** (Starting Position D1–D4, Kiwipete D1–D3, Positions 3/4/5).
- Hỗ trợ đầy đủ: Nhập thành gần/xa (kể cả khi `b1`/`b8` bị tấn công), Bắt tốt qua đường (kể cả hóa giải chiếu & chặn ghim chéo/ngang), Phong cấp đủ 4 quân (`Q`, `R`, `B`, `N`).
- Đầy đủ điều kiện hòa cờ FIDE: **Stalemate**, **Lặp thế cờ 3 lần (Threefold Repetition)**, **Luật 50 nước (50-Move Rule)**, **Thiếu quân chiếu hết (Insufficient Material)**.
- **Zobrist Hashing 64-bit** cập nhật từng bước O(1), đọc/xuất **FEN**, định dạng ký hiệu **SAN** chuẩn và xuất ván cờ ra **PGN**.

### 2. Trí tuệ nhân tạo nâng cao (`ai/`)
- **4 mức độ khó**: `EASY (D2)`, `NORMAL (D3)`, `HARD (D4)`, `MASTER (D6)`.
- **Tìm kiếm tối ưu**: Negamax, Alpha-Beta Pruning, Principal Variation Search (PVS), Null Move Pruning (NMP), Late Move Reductions (LMR), Quiescence Search (khử Horizon Effect), Transposition Table (TT), Move Ordering (TT / MVV-LVA / Killer Moves / History Heuristic), Iterative Deepening kèm giới hạn thời gian thông minh.
- **Tapered Evaluation**: Đánh giá nội suy mượt giữa Trung cuộc và Tàn cuộc (PST cho cả 6 loại quân bao gồm Vua trung cuộc vs tàn cuộc, cặp Tượng, cấu trúc tốt thông/chồng/cô lập, Xe cột mở, khiên tốt bảo vệ Vua).
- **Opening Book** dựng sẵn ~30 biến khai cuộc kinh điển tra cứu O(1) theo Zobrist hash.

### 3. Giao diện Pro v3.0 không đơ UI (`ui/`)
- **AI chạy đa luồng (`threading`)**: Giữ nguyên 60 FPS, không treo cửa sổ khi AI suy nghĩ ở độ sâu lớn.
- **3 chế độ chơi**: Người vs AI (`PvAI`), Người vs Người (`PvP`), AI vs AI (`Demo`).
- **4 chế độ đồng hồ**: `3+2 Blitz`, `5 phút`, `10 phút`, `Không giới hạn`.
- **Thiết kế chuẩn Lichess / Chess.com**: Hero Main Menu, Setup dạng thẻ với 5 ô xem trước chủ đề bàn cờ (**Classic / Emerald / Slate / Midnight / Walnut**), Player Bars tích hợp avatar + quân bị ăn tương phản cao + đồng hồ sáng theo lượt, thanh đánh giá mượt (**Smooth Eval Bar**), nhận diện tên khai cuộc (**Opening Badge**), mũi tên gợi ý chống răng cưa 2x (**Hint**), hộp thoại phong cấp 4 quân có bóng đổ, tua xem lại từng nước đi (`|< < > >|`), chế độ xem bàn cờ sau kết thúc, bảng xếp hạng huy chương Top 3 và 100% tiếng Việt chuẩn.

---

## Cấu trúc dự án

```text
minimax-chess-engine-main/
├── main.py                      # Entry point chạy ứng dụng
├── requirements.txt             # Thư viện phụ thuộc (pygame, pytest)
├── chess_engine/                # Lõi luật cờ vua FIDE
│   ├── constants.py             # Hằng số & bảng Zobrist 64-bit
│   ├── move.py                  # Lớp Move (__slots__, UCI, SAN, 4-piece promotion)
│   ├── board.py                 # GameState, MoveGen, FIDE draws, O(1) undo
│   └── fen_pgn.py               # Parse/Export FEN & xuất PGN
├── ai/                          # Bộ máy trí tuệ nhân tạo
│   ├── evaluation.py            # Tapered Evaluation & Positional Heuristics
│   ├── opening_book.py          # Sách khai cuộc Zobrist O(1)
│   └── search.py                # Negamax, PVS, NMP, LMR, Quiescence, TT, ID
├── ui/                          # Giao diện Pygame đa luồng (UI v3.0)
│   ├── theme.py                 # Hệ thống màu phân tầng, 5 chủ đề bàn cờ & cache font
│   ├── icons.py                 # Bộ icon vector chống răng cưa 2x
│   ├── sound.py                 # Tổng hợp hiệu ứng âm thanh không cần file ngoài
│   ├── widgets.py               # Player Bars, Smooth Eval Bar, AA Arrows, Promotion Card, Keycaps
│   └── app.py                   # ChessApp (Hero Menu, Swatch Setup, Replay, Podium Leaderboard)
├── assets/images/               # 12 ảnh quân cờ PNG
├── tests/                       # Bộ kiểm thử tự động pytest (31 test cases)
│   ├── test_perft.py
│   ├── test_rules.py
│   ├── test_ai.py
│   └── test_ui_smoke.py
└── .github/workflows/ci.yml     # GitHub Actions CI tự động chạy test
```

---

## Cài đặt & Chạy chương trình

```bash
git clone https://github.com/Dai-pq/minimax-chess-engine-main.git
cd minimax-chess-engine-main
pip install -r requirements.txt
python main.py
```

### Chạy bộ kiểm thử tự động

```bash
pytest -v
```

---

## Phím tắt trong ván cờ

| Phím | Chức năng |
| :--- | :--- |
| `Z` | Hoàn tác nước đi (Undo) |
| `H` | Gợi ý nước đi tốt nhất (Hint Arrow) |
| `F` | Lật góc nhìn bàn cờ Trắng / Đen |
| `←` / `→` | Tua lùi / tiến xem lại lịch sử nước đi |
| `P` | Xuất biên bản ván cờ ra file `.pgn` trong `exports/` |
| `T` | Đổi nhanh 5 chủ đề màu bàn cờ (Classic / Emerald / Slate / Midnight / Walnut) |
| `M` | Bật / tắt âm thanh |
| `R` | Chơi lại ván mới |
| `ESC` | Hủy chọn phong cấp / Quay về Menu |

---

## Benchmark nâng cấp (Trước vs Sau)

| Tiêu chí | Phiên bản cũ | Phiên bản nâng cấp |
| :--- | :---: | :---: |
| Perft Kiwipete Depth 2 | 2,038 (**FAIL**) | **2,039 (PASS)** |
| Nhập thành xa (`b1` bị chiếu) & En Passant biên | **3 lỗi luật** | **100% chuẩn FIDE** |
| Trung cuộc HARD (Depth 4) | 10.5 – 15.7 giây (đơ UI) | **~1.6 giây** (đa luồng mượt 60 FPS) |
| Độ sâu tối đa khả dụng | Depth 4 | **Depth 5–6 (MASTER)** |
| Ưu tiên chiếu hết Mate-in-1 | 0 / 10 lần | **10 / 10 lần** |
| Kiểm thử tự động | Không có | **31 test cases `pytest` + CI** |
