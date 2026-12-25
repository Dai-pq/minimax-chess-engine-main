import json
import math
import os
import random
import time

import pygame as p

import ChessEngine
import ChienKoNgu


# =========================
# CAU HINH CHUNG
# =========================
WIDTH = HEIGHT = 512
MOVE_LOG_PANEL_WIDTH = 320
MOVE_LOG_PANEL_HEIGHT = HEIGHT
SCREEN_WIDTH = WIDTH + MOVE_LOG_PANEL_WIDTH
SCREEN_HEIGHT = HEIGHT

DIMENSION = 8
SQ_SIZE = HEIGHT // DIMENSION
MAX_FPS = 60
IMAGES = {}

LEADERBOARD_FILE = "leaderboard.json"

BG = p.Color("#17191f")
PANEL = p.Color("#22252d")
CARD = p.Color("#2c303a")
WHITE = p.Color("white")
MUTED = p.Color("#b9bec9")
ACCENT = p.Color("#4f8cff")
SUCCESS = p.Color("#4caf70")
DANGER = p.Color("#d9534f")
GOLD = p.Color("#e4b84f")


# =========================
# DU LIEU XEP HANG
# =========================
def load_leaderboard():
    if not os.path.exists(LEADERBOARD_FILE):
        return []
    try:
        with open(LEADERBOARD_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_leaderboard(data):
    try:
        with open(LEADERBOARD_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as ex:
        print("Không thể lưu bảng xếp hạng:", ex)


def add_leaderboard_result(difficulty, time_mode, elapsed_seconds, side):
    data = load_leaderboard()
    data.append({
        "difficulty": difficulty,
        "mode": time_mode,
        "time": round(elapsed_seconds, 2),
        "side": side
    })
    # Uu tien do kho cao hon, sau do thoi gian thang nhanh hon
    rank = {"HARD": 3, "NORMAL": 2, "EASY": 1}
    data.sort(key=lambda x: (-rank.get(x.get("difficulty", ""), 0),
                             float(x.get("time", 999999))))
    save_leaderboard(data[:30])


def format_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def format_elapsed(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


# =========================
# TAI ANH
# =========================
def load_images():
    pieces = ["wp", "wR", "wN", "wB", "wQ", "wK",
              "bp", "bR", "bN", "bB", "bQ", "bK"]
    for piece in pieces:
        IMAGES[piece] = p.transform.scale(
            p.image.load(os.path.join("images", piece + ".png")),
            (SQ_SIZE, SQ_SIZE)
        )


# =========================
# CAC HAM VE GIAO DIEN
# =========================
def draw_text(screen, text, size, color, center=None, pos=None, bold=False):
    font = p.font.SysFont("Verdana", size, bold)
    img = font.render(str(text), True, color)
    rect = img.get_rect()
    if center is not None:
        rect.center = center
    elif pos is not None:
        rect.topleft = pos
    screen.blit(img, rect)
    return rect


def draw_button(screen, rect, text, selected=False, danger=False):
    mouse = p.mouse.get_pos()
    hovered = rect.collidepoint(mouse)

    if danger:
        color = DANGER
    elif selected:
        color = ACCENT
    elif hovered:
        color = p.Color("#3a4050")
    else:
        color = CARD

    p.draw.rect(screen, color, rect, border_radius=9)
    p.draw.rect(screen, p.Color("#5a6070"), rect, 1, border_radius=9)
    draw_text(screen, text, 16, WHITE, center=rect.center, bold=True)
    return rect


# =========================
# MENU CHINH
# =========================
def main_menu(screen, clock):
    while True:
        screen.fill(BG)

        draw_text(screen, "CHESS AI", 42, WHITE,
                  center=(SCREEN_WIDTH // 2, 75), bold=True)
        draw_text(screen, "MINIMAX + ALPHA-BETA", 18, ACCENT,
                  center=(SCREEN_WIDTH // 2, 118), bold=True)

        play_rect = p.Rect(SCREEN_WIDTH // 2 - 140, 175, 280, 55)
        rank_rect = p.Rect(SCREEN_WIDTH // 2 - 140, 245, 280, 55)
        guide_rect = p.Rect(SCREEN_WIDTH // 2 - 140, 315, 280, 55)
        quit_rect = p.Rect(SCREEN_WIDTH // 2 - 140, 385, 280, 55)

        draw_button(screen, play_rect, "Chơi mới", selected=True)
        draw_button(screen, rank_rect, "Bảng xếp hạng")
        draw_button(screen, guide_rect, "Hướng dẫn")
        draw_button(screen, quit_rect, "Thoát", danger=True)

        draw_text(screen, "Pygame Chess - AI Minimax Alpha-Beta",
                  12, MUTED, center=(SCREEN_WIDTH // 2, 485))

        for e in p.event.get():
            if e.type == p.QUIT:
                return "quit"
            if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                return "quit"
            if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                if play_rect.collidepoint(e.pos):
                    return "setup"
                if rank_rect.collidepoint(e.pos):
                    show_leaderboard(screen, clock)
                if guide_rect.collidepoint(e.pos):
                    show_guide(screen, clock)
                if quit_rect.collidepoint(e.pos):
                    return "quit"

        p.display.flip()
        clock.tick(MAX_FPS)


# =========================
# THIET LAP TRAN DAU
# =========================
def setup_menu(screen, clock):
    difficulty = 2
    time_mode = "5 MIN"
    side = "WHITE"

    while True:
        screen.fill(BG)
        draw_text(screen, "Thiết lập trận đấu", 30, WHITE,
                  center=(SCREEN_WIDTH // 2, 45), bold=True)

        draw_text(screen, "Độ khó ", 17, MUTED, pos=(150, 100), bold=True)
        easy = p.Rect(150, 130, 160, 50)
        normal = p.Rect(335, 130, 160, 50)
        hard = p.Rect(520, 130, 160, 50)

        draw_button(screen, easy, "EASY - D2", difficulty == 1)
        draw_button(screen, normal, "NORMAL - D3", difficulty == 2)
        draw_button(screen, hard, "HARD - D4", difficulty == 3)

        draw_text(screen, "Thời gian", 17, MUTED, pos=(150, 215), bold=True)
        five = p.Rect(150, 245, 250, 50)
        unlimited = p.Rect(430, 245, 250, 50)
        draw_button(screen, five, "5 phút", time_mode == "5 MIN")
        draw_button(screen, unlimited, "Không giới hạn", time_mode == "UNLIMITED")

        draw_text(screen, "Chọn quân", 17, MUTED, pos=(150, 330), bold=True)
        white = p.Rect(150, 360, 160, 50)
        black = p.Rect(335, 360, 160, 50)
        random_side = p.Rect(520, 360, 160, 50)
        draw_button(screen, white, "Trắng", side == "WHITE")
        draw_button(screen, black, "Đen", side == "BLACK")
        draw_button(screen, random_side, "Ngẫu nhiên", side == "RANDOM")

        back = p.Rect(150, 445, 160, 45)
        start = p.Rect(520, 445, 160, 45)
        draw_button(screen, back, "Quay lại")
        draw_button(screen, start, "Bắt đầu", selected=True)

        for e in p.event.get():
            if e.type == p.QUIT:
                return None
            if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                return "back"
            if e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                if easy.collidepoint(e.pos):
                    difficulty = 1
                elif normal.collidepoint(e.pos):
                    difficulty = 2
                elif hard.collidepoint(e.pos):
                    difficulty = 3
                elif five.collidepoint(e.pos):
                    time_mode = "5 MIN"
                elif unlimited.collidepoint(e.pos):
                    time_mode = "UNLIMITED"
                elif white.collidepoint(e.pos):
                    side = "WHITE"
                elif black.collidepoint(e.pos):
                    side = "BLACK"
                elif random_side.collidepoint(e.pos):
                    side = "RANDOM"
                elif back.collidepoint(e.pos):
                    return "back"
                elif start.collidepoint(e.pos):
                    if side == "RANDOM":
                        actual_side = random.choice(["WHITE", "BLACK"])
                    else:
                        actual_side = side

                    # Chờ người dùng nhả chuột trước khi vào game
                    while p.mouse.get_pressed()[0]:
                        for event in p.event.get():
                            if event.type == p.QUIT:
                                return None
                        clock.tick(60)

                    # Xóa các click cũ còn trong hàng đợi
                    p.event.clear(p.MOUSEBUTTONDOWN)
                    p.event.clear(p.MOUSEBUTTONUP)

                    return {
                        "difficulty": difficulty,
                        "time_mode": time_mode,
                        "side": actual_side
                    }

        p.display.flip()
        clock.tick(MAX_FPS)


def play_game(screen, clock, settings):
    ChienKoNgu.setDifficulty(settings["difficulty"])

    # =========================
    # RESET INPUT KHI VAO TRAN
    # =========================
    p.event.clear()

    # Chờ chuột được nhả hoàn toàn
    while p.mouse.get_pressed()[0]:
        for event in p.event.get():
            if event.type == p.QUIT:
                return "quit"
        clock.tick(60)

    # =========================
    # TAO TRAN MOI
    # =========================
    gs = ChessEngine.GameState()
    validMoves = gs.getValidMoves()

    human_white = settings["side"] == "WHITE"
    playerOne = human_white
    playerTwo = not human_white

    timed = settings["time_mode"] == "5 MIN"
    white_time = 300.0
    black_time = 300.0

    moveMade = False
    animate = False
    gameOver = False
    result_text = ""
    result_saved = False

    sqSelected = ()
    playerClicks = []

    # Reset thời gian sau khi khởi tạo hoàn tất
    last_tick = time.perf_counter()
    game_start = last_tick

    ai_thinking = 0.0
    ai_nodes = 0
    ai_last_move = "-"
# =========================
# BANG XEP HANG
# =========================
def show_leaderboard(screen, clock):
    while True:
        screen.fill(BG)
        draw_text(screen, "BẢNG XẾP HẠNG", 31, GOLD,
                  center=(SCREEN_WIDTH // 2, 42), bold=True)
        draw_text(screen, "Chỉ lưu các trận người chơi thắng AI",
                  13, MUTED, center=(SCREEN_WIDTH // 2, 75))

        headers = ["#", "ĐỘ KHÓ", "CHẾ ĐỘ", "QUÂN", "THỜI GIAN"]
        xs = [105, 185, 335, 510, 655]
        for x, h in zip(xs, headers):
            draw_text(screen, h, 13, WHITE, pos=(x, 105), bold=True)

        data = load_leaderboard()[:10]
        if not data:
            draw_text(screen, "Chưa có kết quả nào.",
                      18, MUTED, center=(SCREEN_WIDTH // 2, 245))
        else:
            y = 140
            for i, item in enumerate(data, 1):
                vals = [
                    i,
                    item.get("difficulty", ""),
                    item.get("mode", ""),
                    item.get("side", ""),
                    format_elapsed(float(item.get("time", 0)))
                ]
                for x, value in zip(xs, vals):
                    draw_text(screen, value, 13, WHITE, pos=(x, y))
                y += 31

        back = p.Rect(SCREEN_WIDTH // 2 - 100, 455, 200, 42)
        draw_button(screen, back, "Quay lại")

        for e in p.event.get():
            if e.type == p.QUIT:
                return
            if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                return
            if e.type == p.MOUSEBUTTONDOWN and e.button == 1 and back.collidepoint(e.pos):
                return

        p.display.flip()
        clock.tick(MAX_FPS)


# =========================
# HUONG DAN
# =========================
def show_guide(screen, clock):
    lines = [
        "1. Chọn độ khó AI: Easy / Normal / Hard.",
        "2. Chọn 5 phút mỗi bên hoặc không giới hạn.",
        "3. Chọn quân Trắng, Đen hoặc Ngẫu nhiên.",
        "4. Click quân cờ, sau đó click ô đích để di chuyển.",
        "5. Z: Undo  |  R: Chơi lại  |  ESC: Về menu.",
        "6. Ô vua sẽ được tô đỏ khi đang bị chiếu.",
        "7. Hai ô của nước đi gần nhất sẽ được tô màu vàng."
    ]

    while True:
        screen.fill(BG)
        draw_text(screen, "Hướng dẫn", 31, WHITE,
                  center=(SCREEN_WIDTH // 2, 55), bold=True)

        y = 120
        for line in lines:
            draw_text(screen, line, 16, MUTED, pos=(115, y))
            y += 45

        back = p.Rect(SCREEN_WIDTH // 2 - 100, 450, 200, 42)
        draw_button(screen, back, "Quay lại")

        for e in p.event.get():
            if e.type == p.QUIT:
                return
            if e.type == p.KEYDOWN and e.key == p.K_ESCAPE:
                return
            if e.type == p.MOUSEBUTTONDOWN and e.button == 1 and back.collidepoint(e.pos):
                return

        p.display.flip()
        clock.tick(MAX_FPS)


# =========================
# TRO CHOI
# =========================
def play_game(screen, clock, settings):
    ChienKoNgu.setDifficulty(settings["difficulty"])

    gs = ChessEngine.GameState()
    validMoves = gs.getValidMoves()

    human_white = settings["side"] == "WHITE"
    playerOne = human_white
    playerTwo = not human_white

    timed = settings["time_mode"] == "5 MIN"
    white_time = 300.0
    black_time = 300.0

    moveMade = False
    animate = False
    gameOver = False
    result_text = ""
    result_saved = False

    sqSelected = ()
    playerClicks = []

    last_tick = time.perf_counter()
    game_start = last_tick

    ai_thinking = 0.0
    ai_nodes = 0
    ai_last_move = "-"

    while True:
        now = time.perf_counter()
        delta = now - last_tick
        last_tick = now

        # Dong ho chi chay khi tran chua ket thuc.
        # Thoi gian AI tinh toan duoc tru bang chinh khoang thoi gian thuc.
        if timed and not gameOver:
            if gs.whiteToMove:
                white_time -= delta
                if white_time <= 0:
                    white_time = 0
                    gameOver = True
                    result_text = "BLACK WIN - WHITE TIME OUT"
            else:
                black_time -= delta
                if black_time <= 0:
                    black_time = 0
                    gameOver = True
                    result_text = "WHITE WIN - BLACK TIME OUT"

        humanTurn = ((gs.whiteToMove and playerOne) or
                     (not gs.whiteToMove and playerTwo))

        for e in p.event.get():
            if e.type == p.QUIT:
                return "quit"

            if e.type == p.KEYDOWN:
                if e.key == p.K_ESCAPE:
                    return "menu"

                if e.key == p.K_z and len(gs.moveLog) > 0:
                    # Undo ca nuoc nguoi choi va AI neu co the
                    gs.undoMove()
                    if len(gs.moveLog) > 0:
                        gs.undoMove()
                    validMoves = gs.getValidMoves()
                    moveMade = False
                    animate = False
                    gameOver = False
                    result_text = ""
                    result_saved = False
                    sqSelected = ()
                    playerClicks = []
                    last_tick = time.perf_counter()

                elif e.key == p.K_r:
                    return "restart"

            elif e.type == p.MOUSEBUTTONDOWN and e.button == 1:
                pos = e.pos

                # =========================
                # NUT DIEU KHIEN
                # =========================
                menu_rect = p.Rect(WIDTH + 18, 458, 88, 38)
                restart_rect = p.Rect(WIDTH + 116, 458, 88, 38)
                undo_rect = p.Rect(WIDTH + 214, 458, 88, 38)

                if menu_rect.collidepoint(pos):
                    return "menu"

                elif restart_rect.collidepoint(pos):
                    return "restart"

                elif undo_rect.collidepoint(pos):
                    if len(gs.moveLog) > 0 and not gameOver:
                        gs.undoMove()

                        # Undo cả lượt AI
                        if len(gs.moveLog) > 0:
                            gs.undoMove()

                        validMoves = gs.getValidMoves()
                        moveMade = False
                        animate = False
                        gameOver = False
                        result_text = ""
                        result_saved = False
                        sqSelected = ()
                        playerClicks = []

                        last_tick = time.perf_counter()

                    continue

                # =========================
                # NUT KET QUA
                # =========================
                if gameOver:
                    again = p.Rect(
                        WIDTH // 2 - 130,
                        HEIGHT // 2 + 58,
                        120,
                        42
                    )

                    home = p.Rect(
                        WIDTH // 2 + 10,
                        HEIGHT // 2 + 58,
                        120,
                        42
                    )

                    if again.collidepoint(pos):
                        return "restart"

                    elif home.collidepoint(pos):
                        return "menu"

                    continue

                # =========================
                # CLICK BAN CO
                # =========================
                if humanTurn:
                    col = pos[0] // SQ_SIZE
                    row = pos[1] // SQ_SIZE

                    # Click sang panel bên phải
                    if col >= 8 or row >= 8:
                        sqSelected = ()
                        playerClicks = []
                        continue

                    if sqSelected == (row, col):
                        sqSelected = ()
                        playerClicks = []

                    else:
                        sqSelected = (row, col)
                        playerClicks.append(sqSelected)

                    if len(playerClicks) == 2:
                        move = ChessEngine.Move(
                            playerClicks[0],
                            playerClicks[1],
                            gs.board
                        )

                        if move in validMoves:
                            move = validMoves[validMoves.index(move)]

                            gs.makeMove(move)

                            moveMade = True
                            animate = True

                            sqSelected = ()
                            playerClicks = []

                            print("PLAYER:", move.getChessNotation())

                        else:
                            playerClicks = [sqSelected]

        if moveMade and not gameOver:
            if animate and len(gs.moveLog) > 0:
                animateMove(gs.moveLog[-1], screen, gs.board, clock)
                # Khong tinh thoi gian animation vao dong ho ben tiep theo
                last_tick = time.perf_counter()

            validMoves = gs.getValidMoves()
            moveMade = False
            animate = False

            if gs.checkMate:
                gameOver = True
                result_text = "BLACK WIN" if gs.whiteToMove else "WHITE WIN"
            elif gs.staleMate:
                gameOver = True
                result_text = "DRAW"

        # Tinh lai luot sau khi nguoi choi vua di
        humanTurn = ((gs.whiteToMove and playerOne) or
                     (not gs.whiteToMove and playerTwo))

        # AI MOVE
        if not gameOver and not humanTurn:
            ai_start = time.perf_counter()

            AIMove = ChienKoNgu.findBestMoveMinimax(gs, validMoves)
            if AIMove is None and validMoves:
                AIMove = ChienKoNgu.findRandomMove(validMoves)

            ai_end = time.perf_counter()
            ai_thinking = ai_end - ai_start

            # Neu ChienKoNgu co bien nodes thi lay de hien thi.
            ai_nodes = getattr(ChienKoNgu, "nodes", 0)

            # Tru thoi gian AI da suy nghi ngay lap tuc.
            # Sau do reset moc thoi gian de khong tru lap lai.
            if timed:
                if gs.whiteToMove:
                    white_time -= ai_thinking
                    if white_time <= 0:
                        white_time = 0
                        gameOver = True
                        result_text = "BLACK WIN - WHITE TIME OUT"
                else:
                    black_time -= ai_thinking
                    if black_time <= 0:
                        black_time = 0
                        gameOver = True
                        result_text = "WHITE WIN - BLACK TIME OUT"

            last_tick = time.perf_counter()

            if not gameOver and AIMove is not None:
                ai_last_move = AIMove.getChessNotation()
                gs.makeMove(AIMove)
                moveMade = True
                animate = True
                print("AI:", ai_last_move,
                      "| Time:", round(ai_thinking, 3),
                      "| Nodes:", ai_nodes)

        # Xu ly nuoc AI ngay trong cung vong lap
        if moveMade and not gameOver:
            if animate and len(gs.moveLog) > 0:
                animateMove(gs.moveLog[-1], screen, gs.board, clock)
                last_tick = time.perf_counter()

            validMoves = gs.getValidMoves()
            moveMade = False
            animate = False

            if gs.checkMate:
                gameOver = True
                result_text = "BLACK WIN" if gs.whiteToMove else "WHITE WIN"
            elif gs.staleMate:
                gameOver = True
                result_text = "DRAW"

        elapsed = time.perf_counter() - game_start

        # Luu xep hang 1 lan neu nguoi choi thang AI
        if gameOver and not result_saved:
            human_won = (
                (human_white and result_text.startswith("WHITE WIN")) or
                ((not human_white) and result_text.startswith("BLACK WIN"))
            )
            if human_won:
                add_leaderboard_result(
                    ChienKoNgu.getDifficultyName(),
                    settings["time_mode"],
                    elapsed,
                    settings["side"]
                )
            result_saved = True

        drawGameState(
            screen, gs, validMoves, sqSelected,
            white_time, black_time, timed,
            ai_thinking, ai_nodes, ai_last_move,
            settings
        )

        if gameOver:
            action = draw_result_overlay(screen, result_text, settings)
            # action duoc xu ly bang click ben duoi

        # Nut panel
        menu_rect = p.Rect(WIDTH + 18, 458, 88, 38)
        restart_rect = p.Rect(WIDTH + 116, 458, 88, 38)
        undo_rect = p.Rect(WIDTH + 214, 458, 88, 38)
        draw_small_button(screen, menu_rect, "MENU")
        draw_small_button(screen, restart_rect, "RESTART")
        draw_small_button(screen, undo_rect, "UNDO")

        # Bat click cho cac nut panel / popup.
        # Lay state chuot de tranh can thay doi cau truc event phia tren.
        if p.mouse.get_pressed()[0]:
            pos = p.mouse.get_pos()
            if menu_rect.collidepoint(pos):
                wait_mouse_release(clock)
                return "menu"
            if restart_rect.collidepoint(pos):
                wait_mouse_release(clock)
                return "restart"
            if undo_rect.collidepoint(pos) and len(gs.moveLog) > 0 and not gameOver:
                wait_mouse_release(clock)
                gs.undoMove()
                if len(gs.moveLog) > 0:
                    gs.undoMove()
                validMoves = gs.getValidMoves()
                sqSelected = ()
                playerClicks = []
                last_tick = time.perf_counter()

            if gameOver:
                again = p.Rect(WIDTH // 2 - 130, HEIGHT // 2 + 58, 120, 42)
                home = p.Rect(WIDTH // 2 + 10, HEIGHT // 2 + 58, 120, 42)
                if again.collidepoint(pos):
                    wait_mouse_release(clock)
                    return "restart"
                if home.collidepoint(pos):
                    wait_mouse_release(clock)
                    return "menu"

        p.display.flip()
        clock.tick(MAX_FPS)


def wait_mouse_release(clock):
    while p.mouse.get_pressed()[0]:
        for e in p.event.get():
            if e.type == p.QUIT:
                return
        clock.tick(60)


# =========================
# VE BAN CO
# =========================
def drawGameState(screen, gs, validMoves, sqSelected,
                  white_time, black_time, timed,
                  ai_thinking, ai_nodes, ai_last_move, settings):
    drawBoard(screen)
    highlightMove(screen, gs, validMoves, sqSelected)
    drawPieces(screen, gs.board)
    drawMoveLog(
        screen, gs, white_time, black_time, timed,
        ai_thinking, ai_nodes, ai_last_move, settings
    )


def drawBoard(screen):
    colors = [p.Color("#f0d9b5"), p.Color("#b58863")]
    for r in range(DIMENSION):
        for c in range(DIMENSION):
            p.draw.rect(
                screen,
                colors[(r + c) % 2],
                p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            )


def highlightMove(screen, gs, validMoves, sqSelected):
    sq = p.Surface((SQ_SIZE, SQ_SIZE))
    sq.set_alpha(105)

    # Nuoc vua di
    if len(gs.moveLog) != 0:
        sq.fill(p.Color("yellow"))
        screen.blit(sq, (
            gs.moveLog[-1].startCol * SQ_SIZE,
            gs.moveLog[-1].startRow * SQ_SIZE
        ))
        screen.blit(sq, (
            gs.moveLog[-1].endCol * SQ_SIZE,
            gs.moveLog[-1].endRow * SQ_SIZE
        ))

    # O dang chon va cac nuoc hop le
    if sqSelected != ():
        r, c = sqSelected
        if (0 <= r < 8 and 0 <= c < 8 and
                gs.board[r][c][0] == ('w' if gs.whiteToMove else 'b')):
            sq.fill(p.Color("blue"))
            screen.blit(sq, (c * SQ_SIZE, r * SQ_SIZE))

            sq.fill(p.Color("cyan"))
            for move in validMoves:
                if move.startRow == r and move.startCol == c:
                    screen.blit(
                        sq,
                        (move.endCol * SQ_SIZE, move.endRow * SQ_SIZE)
                    )

    # Vua dang bi chieu
    in_check = getattr(gs, "inCheck", False)
    if callable(in_check):
        try:
            in_check = in_check()
        except TypeError:
            in_check = False

    if in_check:
        sq.fill(p.Color("red"))
        if gs.whiteToMove:
            king = gs.whiteKingLocate
        else:
            king = gs.blackKingLocate
        screen.blit(sq, (king[1] * SQ_SIZE, king[0] * SQ_SIZE))


def drawPieces(screen, board):
    for row in range(DIMENSION):
        for col in range(DIMENSION):
            piece = board[row][col]
            if piece != "--":
                screen.blit(
                    IMAGES[piece],
                    p.Rect(col * SQ_SIZE, row * SQ_SIZE, SQ_SIZE, SQ_SIZE)
                )


# =========================
# ANIMATION
# =========================
def animateMove(move, screen, board, clock):
    dR = move.endRow - move.startRow
    dC = move.endCol - move.startCol

    distance = max(abs(dR), abs(dC), 1)
    frames = distance * 6

    colors = [p.Color("#f0d9b5"), p.Color("#b58863")]

    for frame in range(frames + 1):
        r = move.startRow + dR * frame / frames
        c = move.startCol + dC * frame / frames

        drawBoard(screen)
        drawPieces(screen, board)

        color = colors[(move.endRow + move.endCol) % 2]
        endSquare = p.Rect(
            move.endCol * SQ_SIZE,
            move.endRow * SQ_SIZE,
            SQ_SIZE,
            SQ_SIZE
        )
        p.draw.rect(screen, color, endSquare)

        if move.pieceCaptured != "--":
            if getattr(move, "isEnpassantMove", False):
                enPassantRow = (
                    move.endRow + 1
                    if move.pieceCaptured[0] == 'b'
                    else move.endRow - 1
                )
                captureSquare = p.Rect(
                    move.endCol * SQ_SIZE,
                    enPassantRow * SQ_SIZE,
                    SQ_SIZE,
                    SQ_SIZE
                )
                screen.blit(IMAGES[move.pieceCaptured], captureSquare)
            else:
                screen.blit(IMAGES[move.pieceCaptured], endSquare)

        if move.pieceMoved != "--":
            screen.blit(
                IMAGES[move.pieceMoved],
                p.Rect(c * SQ_SIZE, r * SQ_SIZE, SQ_SIZE, SQ_SIZE)
            )

        p.display.flip()
        clock.tick(120)


# =========================
# PANEL BEN PHAI
# =========================
def drawMoveLog(screen, gs, white_time, black_time, timed,
                ai_thinking, ai_nodes, ai_last_move, settings):
    panel = p.Rect(WIDTH, 0, MOVE_LOG_PANEL_WIDTH, HEIGHT)
    p.draw.rect(screen, PANEL, panel)

    x = WIDTH + 18
    draw_text(screen, "CHESS AI", 22, WHITE, pos=(x, 12), bold=True)

    diff = ChienKoNgu.getDifficultyName()
    depth = ChienKoNgu.getDifficultyDepth()

    draw_text(screen, f"AI: {diff}   |   Depth: {depth}",
              14, ACCENT, pos=(x, 47), bold=True)
    draw_text(screen, f"Bạn chơi: {settings['side']}",
              13, MUTED, pos=(x, 72))

    # Dong ho
    timer_box = p.Rect(x, 101, 284, 70)
    p.draw.rect(screen, CARD, timer_box, border_radius=8)

    if timed:
        draw_text(screen, "WHITE", 12, MUTED, pos=(x + 12, 111))
        draw_text(screen, format_time(white_time), 22, WHITE,
                  pos=(x + 12, 132), bold=True)

        draw_text(screen, "BLACK", 12, MUTED, pos=(x + 168, 111))
        draw_text(screen, format_time(black_time), 22, WHITE,
                  pos=(x + 168, 132), bold=True)
    else:
        draw_text(screen, "THỜI GIAN: KHÔNG GIỚI HẠN",
                  14, WHITE, center=timer_box.center, bold=True)

    # AI info
    draw_text(screen, "Thông tin AI", 14, WHITE,
              pos=(x, 187), bold=True)
    draw_text(screen, f"Nước vua đi: {ai_last_move}",
              12, MUTED, pos=(x, 211))
    draw_text(screen, f"Thời gian suy nghĩ: {ai_thinking:.3f}s",
              12, MUTED, pos=(x, 232))
    if ai_nodes:
        draw_text(screen, f"Nodes: {ai_nodes:,}",
                  12, MUTED, pos=(x, 253))

    # Lich su
    draw_text(screen, "Lịch sử nước đi", 14, WHITE,
              pos=(x, 282), bold=True)

    moveLog = gs.moveLog
    moveTexts = []
    for i in range(0, len(moveLog), 2):
        s = f"{i // 2 + 1}. {moveLog[i]}"
        if i + 1 < len(moveLog):
            s += f"   {moveLog[i + 1]}"
        moveTexts.append(s)

    # Chi hien cac nuoc gan nhat de khong tran panel
    visible = moveTexts[-6:]
    y = 309
    for text in visible:
        draw_text(screen, text, 12, MUTED, pos=(x, y))
        y += 22

    draw_text(screen, "Z: Undo   R: Restart   ESC: Menu",
              10, p.Color("#8f96a3"), pos=(x, 438))


def draw_small_button(screen, rect, text):
    color = p.Color("#363b47")
    if rect.collidepoint(p.mouse.get_pos()):
        color = p.Color("#495064")
    p.draw.rect(screen, color, rect, border_radius=6)
    draw_text(screen, text, 10, WHITE, center=rect.center, bold=True)


# =========================
# KET QUA
# =========================
def draw_result_overlay(screen, result_text, settings):
    overlay = p.Surface((WIDTH, HEIGHT), p.SRCALPHA)
    overlay.fill((0, 0, 0, 155))
    screen.blit(overlay, (0, 0))

    box = p.Rect(76, 145, 360, 220)
    p.draw.rect(screen, p.Color("#20242d"), box, border_radius=14)
    p.draw.rect(screen, ACCENT, box, 2, border_radius=14)

    if result_text == "DRAW":
        title = "HOA"
        color = GOLD
    elif ((settings["side"] == "WHITE" and result_text.startswith("WHITE WIN")) or
          (settings["side"] == "BLACK" and result_text.startswith("BLACK WIN"))):
        title = "Bạn thắng!"
        color = SUCCESS
    else:
        title = "Bạn thua!"
        color = DANGER

    draw_text(screen, title, 30, color,
              center=(WIDTH // 2, 190), bold=True)
    draw_text(screen, result_text, 13, WHITE,
              center=(WIDTH // 2, 232))
    draw_text(screen,
              f"AI: {ChienKoNgu.getDifficultyName()} - Depth {ChienKoNgu.getDifficultyDepth()}",
              12, MUTED, center=(WIDTH // 2, 260))

    again = p.Rect(WIDTH // 2 - 130, HEIGHT // 2 + 58, 120, 42)
    home = p.Rect(WIDTH // 2 + 10, HEIGHT // 2 + 58, 120, 42)
    draw_button(screen, again, "Chơi lại", selected=True)
    draw_button(screen, home, "MENU")
    return again, home


# =========================
# MAIN
# =========================
def main():
    p.init()
    p.display.set_caption("Chess AI - Minimax + Alpha-Beta")
    screen = p.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    clock = p.time.Clock()

    try:
        load_images()
    except (FileNotFoundError, p.error) as ex:
        print("LỖI TẢI ANH QUÂN CỜ:", ex)
        print("Hãy đảm bảo thư mục images nằm cùng thư mục với ChessMain.py")
        p.quit()
        return

    while True:
        action = main_menu(screen, clock)

        if action == "quit":
            break

        if action == "setup":
            settings = setup_menu(screen, clock)

            if settings is None:
                break
            if settings == "back":
                continue

            while True:
                result = play_game(screen, clock, settings)

                if result == "quit":
                    p.quit()
                    return
                if result == "menu":
                    break
                if result == "restart":
                    continue

    p.quit()


if __name__ == "__main__":
    main()
