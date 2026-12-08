#!/usr/bin/env python3
"""Writes ICE PEAK's starting assets as an ordinary Clementina project.

This script only seeded the project. From here on the assets are edited in
Clementina Studio (open clementina.yaml): the art lives in the drawings
(assets/drawings), which Studio packs into the tile banks. Don't run it again
unless you want to start the art over: it overwrites the files it writes.

    python3 tools/gen_assets.py [--sdk ../../clementina-sdk]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SDK = os.path.join(ROOT, "..", "..", "clementina-sdk")
if "--sdk" in sys.argv:
    SDK = sys.argv[sys.argv.index("--sdk") + 1]


def write(path, obj):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w") as f:
        json.dump(obj, f, indent=1)
        f.write("\n")


def rgb(h):
    v = int(h.lstrip("#"), 16)
    r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


# ---------------------------------------------------------------------------
# Palettes: name -> eight colors. Index 0 of a sprite palette is transparent.
# ---------------------------------------------------------------------------
PALETTES = [
    ("ui",    ["#000000", "#203060", "#5070c0", "#90a8e0", "#c0d0f0", "#d8e4f8", "#eef4ff", "#ffffff"]),
    ("sky",   ["#0b1030", "#ffffff", "#2a2f6a", "#3c4690", "#5868b8", "#8090d8", "#b8c4f0", "#e8ecff"]),
    ("ice",   ["#0b1030", "#123a7a", "#2a78c8", "#58b0f0", "#a8e0ff", "#ffffff", "#0c2450", "#7cc8f8"]),
    ("rock",  ["#0b1030", "#2a1a10", "#5a3a22", "#8a5a32", "#b88250", "#f4f8ff", "#c8d4ea", "#3a2416"]),
    ("flag",  ["#0b1030", "#202020", "#d02828", "#ffcc30", "#a0a0a8", "#f0f0f0", "#802010", "#ffe890"]),
    ("hud",   ["#000000", "#402800", "#806000", "#c09010", "#f0c020", "#ffe060", "#fff0a0", "#ffffff"]),
    ("steel", ["#0b1030", "#1c2030", "#3a4258", "#5c6680", "#8a94ac", "#c4ccdc", "#eef2f8", "#2a3044"]),
    None,
    ("hero",  ["#000000", "#101018", "#c8401c", "#f08048", "#f0b088", "#2e8c50", "#7a4a20", "#b0b0b8"]),
    ("marmot", ["#000000", "#101018", "#8a5a2e", "#b98348", "#ecd2a4", "#2a1810", "#5c3a1c", "#ffffff"]),
    ("bird",  ["#000000", "#101018", "#e03838", "#ff8c30", "#ffd040", "#ffffff", "#801818", "#ffb0a0"]),
    ("item",  ["#000000", "#101018", "#f4f4ec", "#c8ccc0", "#f0c030", "#3c9a3c", "#206a28", "#ffffff"]),
    ("chunk", ["#000000", "#123a7a", "#58b0f0", "#ffffff", "#a8e0ff", "#2a78c8", "#000000", "#000000"]),
    None, None, None,
]
BANK = {p[0]: i for i, p in enumerate(PALETTES) if p}


def palettes():
    ids = []
    for p in PALETTES:
        if p is None:
            ids.append(None)
            continue
        name, colors = p
        write(f"assets/palettes/{name}.palette.json", {"format": "clementina-palette", "version": 1, "id": f"palette:{name}",
                                                       "name": name.capitalize(), "colors": [rgb(c) for c in colors]})
        ids.append(f"palette:{name}")
    write("assets/palette-configs/main.palette-config.json", {"format": "clementina-palette-config", "version": 1,
                                                              "id": "palette-config:main", "name": "Main", "banks": ids})


# ---------------------------------------------------------------------------
# Tilesets
# ---------------------------------------------------------------------------
def grid(rows):
    return [[0 if ch == "." else int(ch, 16) for ch in r] for r in rows]


class Tileset:
    def __init__(self, ident, name):
        self.ident, self.name = ident, name
        self.tiles = [[[0] * 8 for _ in range(8)] for _ in range(256)]
        self.banks = [0] * 256

    def put(self, t, img, bank):
        """An image of 8 x 8 multiples at tile t, laid out as it looks: a 16 x 16
        image takes t, t + 1, t + 16 and t + 17."""
        h, w = len(img), len(img[0])
        for ty in range(h // 8):
            for tx in range(w // 8):
                n = t + ty * 16 + tx
                self.tiles[n] = [row[tx * 8:tx * 8 + 8] for row in img[ty * 8:ty * 8 + 8]]
                self.banks[n] = bank

    def asset(self):
        chr_ = [0] * 6144
        for t in range(256):
            for y in range(8):
                for p in range(3):
                    v = 0
                    for x in range(8):
                        if (self.tiles[t][y][x] >> p) & 1:
                            v |= 1 << x
                    chr_[p * 2048 + t * 8 + y] = v
        return {"format": "clementina-tileset", "version": 1, "id": self.ident, "name": self.name, "bpp": 3, "chr": chr_,
                "authoring": {"tilePaletteBanks": [b if any(any(r) for r in t) else 0 for t, b in zip(self.tiles, self.banks)],
                              "compositions": []}}


# Mountain tiles
T_SKY, T_STAR, T_STAR2 = 0, 1, 2
T_FAR = 3            # far mountain fill
T_FAR_L, T_FAR_R = 4, 5   # its slopes
T_ICE = 16
T_HARD = 17          # steel that doesn't break
T_ROCK = 32
T_ROCK_TOP = 33
T_GROUND = 34
T_FLAG = 48          # 2 x 2: pole and flag
T_CLOUD = 80         # 2 x 1 (64 and 65 are the flag's bottom half)

ICE = grid([
    "11111111",
    "15544441",
    "15433321",
    "14333321",
    "14333321",
    "14332221",
    "14322221",
    "11111111"])
HARD = grid([             # a riveted steel plate: clearly not ice
    "65555551",
    "56444432",
    "54333332",
    "54333332",
    "54333332",
    "54333332",
    "56333362",
    "12222221"])
ROCK = grid([
    "23322332",
    "32277223",
    "37211273",
    "22133122",
    "21433412",
    "73344337",
    "23377332",
    "32222223"])
ROCK_TOP = grid([
    "55555555",
    "66556656",
    "36663366",
    "21133112",
    "21433412",
    "73344337",
    "23377332",
    "32222223"])
GROUND = grid([
    "55555555",
    "55655565",
    "66666666",
    "36633663",
    "33223322",
    "22777222",
    "27222272",
    "22222222"])
STAR = grid([
    "........",
    "........",
    "...1....",
    "..111...",
    "...1....",
    "........",
    "........",
    "........"])
STAR2 = grid([
    "........",
    "......1.",
    "........",
    "........",
    "........",
    "..1.....",
    "........",
    "........"])
FAR = grid(["33333333"] * 8)
FAR_L = grid([
    ".......3",
    "......33",
    ".....333",
    "....3333",
    "...33333",
    "..333333",
    ".3333333",
    "33333333"])
FAR_R = [list(reversed(r)) for r in FAR_L]
FLAG = grid([
    "4.......7.......",
    "47......7.......",
    "4222222277......",
    "42232222277.....",
    "42222222222.....",
    "4222222222......",
    "42222222........",
    "4222............",
    "4...............",
    "4...............",
    "4...............",
    "4...............",
    "4...............",
    "4...............",
    "4...............",
    "44..............".replace(".", ".")])
CLOUD = grid([
    "....6666....666.",
    "..66777766.67776",
    ".6777777776777776",
    "6777777777777777",
    "6777777777777776",
    ".66777777777766.",
    "...6666666666...",
    "................"])
CLOUD = [r[:16] for r in CLOUD]


def mountain_tiles():
    ts = Tileset("tileset:mountain", "Mountain")
    ts.put(T_STAR, STAR, BANK["sky"])
    ts.put(T_STAR2, STAR2, BANK["sky"])
    ts.put(T_FAR, FAR, BANK["sky"])
    ts.put(T_FAR_L, FAR_L, BANK["sky"])
    ts.put(T_FAR_R, FAR_R, BANK["sky"])
    ts.banks[T_SKY] = BANK["sky"]
    ts.put(T_ICE, ICE, BANK["ice"])
    ts.put(T_HARD, HARD, BANK["steel"])
    ts.put(T_ROCK, ROCK, BANK["rock"])
    ts.put(T_ROCK_TOP, ROCK_TOP, BANK["rock"])
    ts.put(T_GROUND, GROUND, BANK["rock"])
    ts.put(T_FLAG, FLAG, BANK["flag"])
    ts.put(T_CLOUD, CLOUD, BANK["sky"])
    return ts


# Sprite tiles: each 16 x 16 frame at a 2 x 2 spot of the grid.
HERO_STAND = grid([
    "......1111......",
    ".....155551.....",
    "....15555551....",
    "...1555444551...",
    "...1554141451...",
    "...1554444451...",
    "....15544551....",
    "...1122222211...",
    "..123322223321..",
    "..122322223221..",
    "..1441222214411.",
    "...11222222211..",
    "....12221222 1..".replace(" ", "."),
    "....1221.1221...",
    "...11111.11111..",
    "................"])
HERO_BLINK = [row[:] for row in HERO_STAND]      # the same pose, eyes shut
HERO_BLINK[4] = grid(["...1554444451..."])[0]
HERO_WALK1 = grid([
    "......1111......",
    ".....155551.....",
    "....15555551....",
    "...1555444551...",
    "...1554141451...",
    "...1554444451...",
    "....15544551....",
    "...1122222211...",
    "..123322223321..",
    "..122322223221..",
    "..1441222214411.",
    "...11222222211..",
    "...12221.1221...",
    "..1221....1221..",
    ".11111....11111.",
    "................"])
HERO_JUMP = grid([
    "......1111..141.",
    ".....155551.141.",
    "....15555551141.",
    "...1555444551.1.",
    "...1554141451.1.",
    "...15544444511..",
    "....155445512...",
    "...112222222....",
    "..12332222321...",
    "..1223222232....",
    "..14412222221...",
    "...1122222211...",
    "....12221222....",
    "...1221...1221..",
    "...111.....111..",
    "................"])
HERO_SWING1 = grid([
    "....1111...777..",
    "...155551.17771.",
    "..15555551.761..",
    ".1555444551.6...",
    ".1554141451.6...",
    ".1554444451.6...",
    "..15544551.16...",
    ".1122222211461..",
    "123322223324441.",
    "122322223221.1..",
    "1441222222211...",
    ".11222222211....",
    "..12221.1221....",
    "..1221...1221...",
    ".11111...11111..",
    "................"])
HERO_SWING2 = grid([
    "....1111........",
    "...155551.......",
    "..15555551......",
    ".1555444551.....",
    ".1554141451.....",
    ".1554444451.....",
    "..15544551......",
    ".1122222211..1..",
    "1233222233666667",
    "1223222232441677",
    "1441222222211.77",
    ".11222222211....",
    "..12221.1221....",
    "..1221...1221...",
    ".11111...11111..",
    "................"])
HERO_DEAD = grid([
    "................",
    "................",
    "................",
    "................",
    "....1111........",
    "...15555111111..",
    "..155554412221..",
    ".1555441412321..",
    ".1554444412221..",
    ".1554444412441..",
    "..1554411222211.",
    "...111111222221.",
    "..122221122221..",
    ".11111111111111.",
    "................",
    "................"])
MARMOT_1 = grid([
    "................",
    "................",
    "................",
    "....11........1.",
    "...1661......131",
    "...1221111111661",
    "..12222333331661",
    ".125222222222661",
    "154422222222221.",
    "144422222222221.",
    ".1112222242221..",
    "....111444441...",
    "...166111661....",
    "...1661.1661....",
    "....11...11.....",
    "................"])
MARMOT_2 = grid([
    "................",
    "................",
    "................",
    "....11........1.",
    "...1661......131",
    "...1221111111661",
    "..12222333331661",
    ".125222222222661",
    "154422222222221.",
    "144422222222221.",
    ".1112222242221..",
    "..11111444441...",
    ".1661..1111661..",
    ".1661.....1661..",
    "..11.......11...",
    "................"])
BIRD_1 = grid([
    "...111..........",
    "..12221....11...",
    ".1222221..1221..",
    "..122222112221..",
    "....12222222255.",
    "...1222222221541",
    "..12333322221441",
    "...1111111111.1."])
BIRD_2 = grid([
    "................",
    "...........11...",
    "..........12221.",
    "...111112222241.",
    "..1222222222541.",
    ".12333322222144.",
    ".1222222221...1.",
    "..1111111......."])
ITEM = grid([
    ".......11.......",
    "......1221......",
    "....11222211....",
    "...1222222221...",
    "..122224422221..",
    "...1224744221...",
    "...1224444221...",
    "..122224422221..",
    "...1333333331...",
    "....11333311....",
    "......1331111...",
    "...11115655551..",
    "..15555561111...",
    "...1111561......",
    ".......11.......",
    "................"])
CHUNK = grid([
    "..1111..",
    ".124221.",
    "12433221",
    "12322221",
    "12222221",
    ".122221.",
    "..1111..",
    "........"])

SP = {  # frame name -> (top-left tile, image, palette)
    "hero_stand": (2, HERO_STAND, "hero"),      # tile 0 stays blank
    "hero_walk": (4, HERO_WALK1, "hero"),
    "hero_jump": (6, HERO_JUMP, "hero"),
    "hero_swing1": (8, HERO_SWING1, "hero"),
    "hero_swing2": (10, HERO_SWING2, "hero"),
    "hero_dead": (12, HERO_DEAD, "hero"),
    "hero_blink": (14, HERO_BLINK, "hero"),
    "marmot_1": (32, MARMOT_1, "marmot"),
    "marmot_2": (34, MARMOT_2, "marmot"),
    "bird_1": (64, BIRD_1, "bird"),
    "bird_2": (66, BIRD_2, "bird"),
    "item": (96, ITEM, "item"),
    "chunk": (98, CHUNK, "chunk"),
}


def sprite_tiles():
    ts = Tileset("tileset:sprites", "Sprites")
    for t, img, pal in SP.values():
        ts.put(t, img, BANK[pal])
    return ts


# UI tiles: the font at its ASCII codes, see-through; the same letters on a
# solid panel at code + 128; a panel tile, its edge, and a logo block.
T_PANEL, T_LOGO, T_LOGO_SHADE, T_EDGE = 1, 2, 3, 4


def ui_tiles():
    ts = Tileset("tileset:ui", "UI")
    glyphs = json.load(open(os.path.join(SDK, "specs/video.json")))["chr"]["default"]["glyphs"]
    for code in range(32, 128):
        rows = bytes.fromhex(glyphs[code])
        ts.tiles[code] = [[7 if (rows[y] >> x) & 1 else 0 for x in range(8)] for y in range(8)]
        ts.banks[code] = BANK["ui"]
        ts.tiles[code + 128] = [[7 if (rows[y] >> x) & 1 else 1 for x in range(8)] for y in range(8)]
        ts.banks[code + 128] = BANK["ui"]
    ts.tiles[T_PANEL] = [[1] * 8 for _ in range(8)]
    ts.tiles[T_EDGE] = [[3] * 8] + [[1] * 8 for _ in range(7)]
    ts.tiles[T_LOGO] = grid(["77777766", "76666665", "76666665", "76666665", "76666665", "76666665", "66666655", "65555554"])
    ts.tiles[T_LOGO_SHADE] = [[2] * 8 for _ in range(8)]
    for t in (T_PANEL, T_LOGO, T_LOGO_SHADE, T_EDGE):
        ts.banks[t] = BANK["ui"]
    return ts


# ---------------------------------------------------------------------------
# Shapes and animations
# ---------------------------------------------------------------------------
def shape(name, frame, boxes=(), extra=()):
    t, img, pal = SP[frame]
    w, h = len(img[0]) // 8, len(img) // 8
    sprites = []
    for ty in range(h):
        for tx in range(w):
            sprites.append({"tile": t + ty * 16 + tx, "x": -w * 4 + tx * 8, "y": -h * 8 + ty * 8,
                            "paletteBank": BANK[pal], "flipX": False, "flipY": False})
    sprites += list(extra)
    s = {"format": "clementina-shape", "version": 1, "id": f"shape:{name}", "name": name, "tilesetId": "tileset:sprites",
         "canvasPixelWidth": 32, "canvasPixelHeight": 32, "originAnchor": "bottom-center",
         "originX": 16, "originY": 32, "sprites": sprites}
    if boxes:
        s["hitboxes"] = [{"x": x, "y": y, "width": bw, "height": bh, "type": ty} for (x, y, bw, bh, ty) in boxes]
    write(f"assets/shapes/{name}.shape.json", s)
    return s["id"]


def animation(name, frames):
    write(f"assets/animations/{name}.animation.json", {"format": "clementina-animation", "version": 1, "id": f"animation:{name}",
                                                       "name": name, "frames": frames})


BODY = (-5, -14, 10, 14, "body")
ENEMY16 = (-6, -11, 12, 11, "enemy")


def sprites():
    shape("hero_stand", "hero_stand", [BODY])
    shape("hero_walk", "hero_walk", [BODY])
    shape("hero_jump", "hero_jump", [BODY, (2, -18, 10, 8, "hammer")])   # the hammer held up: rising into a bird knocks it out
    shape("hero_swing1", "hero_swing1", [BODY])
    shape("hero_swing2", "hero_swing2", [BODY, (4, -10, 12, 8, "hammer")])
    shape("hero_dead", "hero_dead", [])
    shape("hero_blink", "hero_blink", [BODY])
    shape("marmot_1", "marmot_1", [ENEMY16])
    shape("marmot_2", "marmot_2", [ENEMY16])
    shape("bird_1", "bird_1", [(-7, -7, 14, 7, "enemy")])
    shape("bird_2", "bird_2", [(-7, -7, 14, 7, "enemy")])
    shape("item", "item", [(-6, -14, 12, 14, "goal")])
    shape("chunk", "chunk", [])
    animation("hero_idle", [{"shapeId": "shape:hero_stand", "ticks": 150}, {"shapeId": "shape:hero_blink", "ticks": 6}])
    animation("hero_walk", [{"shapeId": "shape:hero_walk", "ticks": 7}, {"shapeId": "shape:hero_stand", "ticks": 7}])
    animation("hero_jump", [{"shapeId": "shape:hero_jump", "ticks": 60}])            # a held pose, as on the NES
    animation("hero_swing", [{"shapeId": "shape:hero_swing1", "ticks": 6}, {"shapeId": "shape:hero_swing2", "ticks": 12}])
    animation("hero_dead", [{"shapeId": "shape:hero_dead", "ticks": 8},              # tumbling
                            {"shapeId": "shape:hero_dead", "ticks": 8, "flipX": True}])
    animation("marmot_walk", [{"shapeId": "shape:marmot_1", "ticks": 9}, {"shapeId": "shape:marmot_2", "ticks": 9}])
    animation("marmot_knocked", [{"shapeId": "shape:marmot_1", "ticks": 5, "flipY": True, "dy": -12},  # legs kicking
                               {"shapeId": "shape:marmot_2", "ticks": 5, "flipY": True, "dy": -12}])
    animation("bird_fly", [{"shapeId": "shape:bird_1", "ticks": 8}, {"shapeId": "shape:bird_2", "ticks": 8}])
    animation("item_glow", [{"shapeId": "shape:item", "ticks": 20}, {"shapeId": "shape:item", "ticks": 20, "dy": -2}])
    animation("chunk_fall", [{"shapeId": "shape:chunk", "ticks": 6}, {"shapeId": "shape:chunk", "ticks": 6, "flipX": True}])


# ---------------------------------------------------------------------------
# The mountain: a map, its stamps, objects and regions
# ---------------------------------------------------------------------------
W, H = 40, 80
GROUND_ROW = 76
FLOORS = 8
SUMMIT_ROW = GROUND_ROW - 6 * (FLOORS + 1)   # 22
SUMMIT_ICE = (8, 16)                         # columns of ice in the summit ledge


def floor_row(k):
    return GROUND_ROW - 6 * k


# Each floor's ice: '#' ice, '=' hard ice, '.' a gap, 36 columns between the walls.
FLOOR_ICE = [
    None,
    "####################################",
    "#########=====##########============",
    "==========######......##############",
    "####......####################......",
    "######========########====##########",
    "....######################......####",
    "####========######....##############",
    "##########......####========########",
]


def cell(tile, bank, chr_alt=False):
    return {"tile": tile, "paletteBank": bank, "flipX": False, "flipY": False, "priority": False, "chrAlt": chr_alt}


def stamp(name, rows, boxes=()):
    h, w = len(rows), len(rows[0])
    cells = [c for row in rows for c in row]
    s = {"format": "clementina-stamp", "version": 1, "id": f"stamp:{name}", "name": name, "tilesetId": "tileset:mountain",
         "altTilesetId": "tileset:mountain", "width": w, "height": h, "cells": cells}
    if boxes:
        s["boxes"] = [{"x": x, "y": y, "width": bw, "height": bh, "type": ty} for (x, y, bw, bh, ty) in boxes]
    write(f"assets/stamps/{name}.stamp.json", s)


def mountain():
    sky = BANK["sky"]
    cells = [cell(T_SKY, sky) for _ in range(W * H)]

    def setc(c, r, tile, bank):
        cells[r * W + c] = cell(tile, bank)

    # stars, scattered
    seed = 7
    for r in range(H):
        for c in range(W):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            if seed % 23 == 0:
                setc(c, r, T_STAR if seed % 2 else T_STAR2, sky)
    # far peaks behind the lower floors
    for c in range(W):
        top = 58 + int(6 * abs(((c * 7) % 40) - 20) / 20)
        for r in range(top, GROUND_ROW):
            setc(c, r, T_FAR, sky)
        setc(c, top - 1, T_FAR_L if (c * 7) % 40 < 20 else T_FAR_R, sky)
    # clouds
    for (c, r) in [(6, 14), (27, 9), (15, 4), (31, 40), (8, 33)]:
        setc(c, r, T_CLOUD, sky)
        setc(c + 1, r, T_CLOUD + 1, sky)
    boxes = []
    rock = BANK["rock"]
    # walls and ground
    for r in range(SUMMIT_ROW, H):
        for c in (0, 1, 38, 39):
            setc(c, r, T_ROCK, rock)
    boxes.append((0, SUMMIT_ROW * 8, 16, (H - SUMMIT_ROW) * 8, "solid"))
    boxes.append((38 * 8, SUMMIT_ROW * 8, 16, (H - SUMMIT_ROW) * 8, "solid"))
    for r in range(GROUND_ROW, H):
        for c in range(2, 38):
            setc(c, r, T_GROUND if r == GROUND_ROW else T_ROCK, rock)
    boxes.append((16, GROUND_ROW * 8, 36 * 8, (H - GROUND_ROW) * 8, "solid"))
    # floors
    for k in range(1, FLOORS + 1):
        r = floor_row(k)
        run_start, run_kind = None, None
        for i, ch in enumerate(FLOOR_ICE[k] + "."):
            c = 2 + i
            kind = {"#": "ice", "=": "solid"}.get(ch)
            if ch == "#":
                setc(c, r, T_ICE, BANK["ice"])
            elif ch == "=":
                setc(c, r, T_HARD, BANK["steel"])
            if kind != run_kind:
                if run_kind == "solid":
                    boxes.append((run_start * 8, r * 8, (c - run_start) * 8, 8, "solid"))
                run_start, run_kind = c, kind
            if kind == "ice":
                boxes.append((c * 8, r * 8, 8, 8, "ice"))
    # the summit: a rock ledge with the flag, and ice in the middle to break through
    for c in range(0, 40):
        if SUMMIT_ICE[0] <= c < SUMMIT_ICE[1]:
            setc(c, SUMMIT_ROW, T_ICE, BANK["ice"])
            boxes.append((c * 8, SUMMIT_ROW * 8, 8, 8, "ice"))
        else:
            setc(c, SUMMIT_ROW, T_ROCK_TOP, rock)
    boxes.append((0, SUMMIT_ROW * 8, SUMMIT_ICE[0] * 8, 8, "solid"))
    boxes.append((SUMMIT_ICE[1] * 8, SUMMIT_ROW * 8, (W - SUMMIT_ICE[1]) * 8, 8, "solid"))
    for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
        setc(30 + dx, SUMMIT_ROW - 2 + dy, T_FLAG + dy * 16 + dx, BANK["flag"])
    # objects: a marmot on most floors, birds high up, the prize at the top
    objects = []
    for k in range(2, FLOORS + 1):
        if k in (2, 3, 4, 5, 7):
            objects.append({"id": f"marmot-{k}", "type": "marmot", "x": 40 if k % 2 else 280, "y": floor_row(k) * 8, "value": 1 if k % 2 else 0})
    for k in (6, 8):
        objects.append({"id": f"bird-{k}", "type": "bird", "x": 160, "y": floor_row(k) * 8 - 28, "value": 0})
    objects.append({"id": "prize", "type": "prize", "x": 160, "y": SUMMIT_ROW * 8, "value": 0})
    regions = [
        {"id": "mountain", "name": "mountain", "x": 0, "y": 0, "width": W * 8, "height": H * 8},
        {"id": "summit", "name": "summit", "x": 16, "y": 0, "width": 36 * 8, "height": SUMMIT_ROW * 8},
    ]
    merged = []
    for b in boxes:   # join neighbouring ice cells into runs: easier to see in Studio
        if merged and b[4] == "ice" and merged[-1][4] == "ice" and merged[-1][1] == b[1] and merged[-1][0] + merged[-1][2] == b[0]:
            last = merged.pop()
            merged.append((last[0], last[1], last[2] + b[2], 8, "ice"))
        else:
            merged.append(b)
    write("assets/backgrounds/mountain.background.json", {
        "format": "clementina-background", "version": 1, "id": "background:mountain", "name": "Mountain", "width": W, "height": H,
        "tilesetId": "tileset:mountain", "altTilesetId": "tileset:mountain", "cells": cells,
        "boxes": [{"x": x, "y": y, "width": bw, "height": bh, "type": ty} for (x, y, bw, bh, ty) in merged],
        "objects": objects, "regions": regions})
    stamp("ice", [[cell(T_ICE, BANK["ice"])]], [(0, 0, 8, 8, "ice")])
    stamp("hard", [[cell(T_HARD, BANK["steel"])]], [(0, 0, 8, 8, "solid")])
    stamp("rock", [[cell(T_ROCK, rock)]], [(0, 0, 8, 8, "solid")])
    stamp("hole", [[cell(T_SKY, sky)]])
    stamp("flag", [[cell(T_FLAG, BANK["flag"]), cell(T_FLAG + 1, BANK["flag"])],
                   [cell(T_FLAG + 16, BANK["flag"]), cell(T_FLAG + 17, BANK["flag"])]])
    stamp("cloud", [[cell(T_CLOUD, sky), cell(T_CLOUD + 1, sky)]])


def overlays():
    ui = BANK["ui"]
    hud_bank = BANK["hud"]

    def blank():
        return [cell(32, ui) for _ in range(1000)]

    def text(cells, col, row, s, bank=ui):
        for i, ch in enumerate(s):
            cells[row * 40 + col + i] = cell(ord(ch), bank)

    hud = blank()
    text(hud, 1, 0, "SCORE", hud_bank)
    text(hud, 16, 0, "FLOOR", hud_bank)
    text(hud, 30, 0, "LIVES", hud_bank)
    write("assets/overlays/hud.overlay.json", {
        "format": "clementina-overlay", "version": 1, "id": "overlay:hud", "name": "HUD", "tilesetId": "tileset:ui", "altTilesetId": "tileset:ui",
        "cells": hud, "placeholders": [
            {"id": "score", "name": "score", "col": 7, "row": 0, "width": 6, "height": 1},
            {"id": "floor", "name": "floor", "col": 22, "row": 0, "width": 1, "height": 1},
            {"id": "lives", "name": "lives", "col": 36, "row": 0, "width": 1, "height": 1},
            {"id": "message", "name": "message", "col": 10, "row": 11, "width": 20, "height": 1}]})
    title = blank()
    # a panel across the middle, the logo in blocks, the text on the panel
    for r in range(3, 23):
        for c in range(2, 38):
            title[r * 40 + c] = cell(T_EDGE if r == 3 else T_PANEL, ui)
    logo = ["#  ##  ###    ###  ###  ##  #  #",
            "# #    #      # #  #   #  # # # ",
            "# #    ##     ###  ##  #### ##  ",
            "# #    #      #    #   #  # # # ",
            "#  ##  ###    #    ### #  # #  #"]
    for i, line in enumerate(logo):
        for j, ch in enumerate(line):
            if ch == "#":
                title[(5 + i) * 40 + 4 + j] = cell(T_LOGO, ui)
                title[(6 + i) * 40 + 5 + j] = title[(6 + i) * 40 + 5 + j] if title[(6 + i) * 40 + 5 + j]["tile"] == T_LOGO else cell(T_LOGO_SHADE, ui)

    def panel_text(col, row, s_, bank=ui):
        for i, ch in enumerate(s_):
            title[row * 40 + col + i] = cell(ord(ch) + 128, bank)

    panel_text(10, 13, "CLIMB TO THE SUMMIT!")
    panel_text(7, 15, "Z JUMP   X HAMMER   ARROWS")
    panel_text(13, 20, "PRESS  START")
    write("assets/overlays/title.overlay.json", {
        "format": "clementina-overlay", "version": 1, "id": "overlay:title", "name": "Title", "tilesetId": "tileset:ui", "altTilesetId": "tileset:ui",
        "cells": title, "placeholders": [{"id": "press", "name": "press", "col": 13, "row": 20, "width": 12, "height": 1}]})


# ---------------------------------------------------------------------------
# Music and sounds
# ---------------------------------------------------------------------------
# WAVEFORM bits.
SINE, TRI, SAW, PULSE, NOISE = 0x08, 0x10, 0x20, 0x40, 0x80


def notes(seq, inst, start=0):
    """seq: (pitch, steps) pairs; a pitch of None is a rest."""
    out, step = [], start
    for pitch, length in seq:
        if pitch is not None:
            out.append({"step": step, "length": length, "pitch": pitch, "instrumentId": f"instrument:{inst}"})
        step += length
    return out


def song(name, bpm, length, voices, loop=None):
    s = {"format": "clementina-song", "version": 1, "id": f"song:{name}", "name": name, "bpm": bpm, "stepsPerBeat": 4, "beatsPerBar": 4,
         "length": length, "voices": [{"pan": pan, "notes": n} for pan, n in voices]}
    if loop is not None:
        s["loopStart"] = loop
    write(f"assets/songs/{name}.song.json", s)


def music():
    # theme: a brisk tune in C major, 4 bars, looping
    lead = [(72, 2), (76, 2), (79, 2), (76, 2), (77, 2), (74, 2), (71, 4),
            (72, 2), (74, 2), (76, 2), (79, 2), (81, 4), (79, 4),
            (77, 2), (76, 2), (74, 2), (72, 2), (74, 2), (76, 2), (74, 4),
            (72, 2), (71, 2), (69, 2), (71, 2), (72, 8)]
    bass = []
    for root in (48, 43, 41, 43, 48, 45, 41, 43):
        bass += [(root, 2), (root + 12, 2), (root + 7, 2), (root + 12, 2)]
    drums_k, drums_s = [], []
    for bar in range(4):
        drums_k += [(36, 2), (None, 2), (None, 2), (None, 2), (36, 2), (None, 2), (None, 2), (None, 2)]
        # The snare is noise, which takes 16 values a cycle: its lowest note.
        drums_s += [(None, 4), (0, 2), (None, 2), (None, 4), (0, 2), (None, 2)]
    song("theme", 132, 64, [(-20, notes(lead, "flute")), (20, notes(bass, "bass")), (0, notes(drums_k, "kick")), (0, notes(drums_s, "snare"))], loop=0)
    song("summit", 120, 32, [(-16, notes([(72, 2), (76, 2), (79, 2), (84, 6), (79, 2), (84, 2), (88, 16)], "flute")),
                             (16, notes([(48, 4), (55, 4), (60, 8), (48, 16)], "bass")), (0, []), (0, [])])
    song("miss", 96, 16, [(0, notes([(71, 2), (70, 2), (69, 2), (68, 10)], "flute")), (0, notes([(47, 4), (46, 4), (45, 8)], "bass")), (0, []), (0, [])])


def sound(name, frames, release=1):
    # Noise takes 16 new values a cycle, so its register value is a 16th of the rate.
    write(f"assets/sounds/{name}.sound.json", {"format": "clementina-sound", "version": 2, "id": f"sound:{name}", "name": name,
                                               "attack": 0, "decay": 0, "sustain": 15, "release": release, "pan": 0,
                                               "frames": [{"freq": round(f / 16) if w & NOISE else f, "volume": v, "pulse": 64, "wave": w,
                                                           "gate": True} for f, v, w in frames]})


def sounds():
    sound("jump", [(6000 + i * 1800, 160 - i * 12, PULSE) for i in range(10)])
    sound("break", [(24000 - i * 1500, 200 - i * 14, NOISE) for i in range(12)])
    sound("bonk", [(9000, 200, SAW), (12000, 180, SAW), (6000, 150, SAW), (4000, 110, SAW), (3000, 60, SAW)])
    sound("item", [(16000, 160, PULSE), (20000, 160, PULSE), (24000, 160, PULSE), (32000, 150, PULSE), (24000, 120, PULSE), (32000, 100, PULSE),
                   (40000, 70, PULSE)])


# ---------------------------------------------------------------------------
# Drawings: the art as pictures, the way it is drawn and edited in Studio.
# Studio packs each bank's drawings into its tiles; every cell remembers the
# tile it packs to ("x,y:tile"), so these keep the numbers the game and maps
# use. Each frame is a layout of tile numbers, None for an empty cell.
# ---------------------------------------------------------------------------
def drawing(ts, name, frames):
    """frames: [(frame name, layout rows of tile numbers)], all the same size."""
    h, w = len(frames[0][1]) * 8, len(frames[0][1][0]) * 8
    out = []
    for fname, layout in frames:
        px = [[0] * w for _ in range(h)]
        tiles = []
        for cy, row in enumerate(layout):
            for cx, t in enumerate(row):
                if t is None or not any(any(r) for r in ts.tiles[t]):
                    continue
                tiles.append(f"{cx * 8},{cy * 8}:{t}")
                for y in range(8):
                    for x in range(8):
                        ink = ts.tiles[t][y][x]
                        px[cy * 8 + y][cx * 8 + x] = ts.banks[t] * 8 + ink if ink else 0
        frame = {"name": fname, "rows": ["".join(f"{v:02x}" for v in r) for r in px]}
        if tiles:
            frame["tiles"] = tiles
        out.append(frame)
    write(f"assets/drawings/{name}.drawing.json", {"format": "clementina-studio-drawing", "version": 1,
                                                    "id": f"drawing-{name}", "name": name, "width": w, "height": h,
                                                    "gridX": 0, "gridY": 0, "tileset": ts.ident, "frames": out})


def two_by_two(t):
    return [[t, t + 1], [t + 16, t + 17]]


def drawings(mountain_ts, sprite_ts, ui_ts):
    m = mountain_ts
    drawing(m, "stars", [("stars", [[T_STAR, T_STAR2]])])
    drawing(m, "far-mountains", [("far mountains", [[T_FAR_L, T_FAR, T_FAR_R]])])
    drawing(m, "ice", [("ice", [[T_ICE]])])
    drawing(m, "steel", [("steel", [[T_HARD]])])
    drawing(m, "rock", [("rock", [[T_ROCK_TOP], [T_ROCK], [T_GROUND]])])
    drawing(m, "flag", [("flag", two_by_two(T_FLAG))])
    drawing(m, "cloud", [("cloud", [[T_CLOUD, T_CLOUD + 1]])])
    s = sprite_ts
    frame = lambda key: (key.split("_", 1)[1], two_by_two(SP[key][0]))
    drawing(s, "hero", [frame(k) for k in ("hero_stand", "hero_walk", "hero_jump", "hero_swing1", "hero_swing2",
                                             "hero_dead", "hero_blink")])
    drawing(s, "marmot", [frame("marmot_1"), frame("marmot_2")])
    drawing(s, "bird", [("1", [[SP["bird_1"][0], SP["bird_1"][0] + 1]]), ("2", [[SP["bird_2"][0], SP["bird_2"][0] + 1]])])
    drawing(s, "edelweiss", [("edelweiss", two_by_two(SP["item"][0]))])
    drawing(s, "ice-chunk", [("chunk", [[SP["chunk"][0]]])])
    u = ui_ts
    drawing(u, "font", [("font", [[32 + r * 16 + c for c in range(16)] for r in range(6)])])
    drawing(u, "font-on-panel", [("font on panel", [[160 + r * 16 + c for c in range(16)] for r in range(6)])])
    drawing(u, "panel", [("panel", [[T_PANEL, T_EDGE, T_LOGO, T_LOGO_SHADE]])])


if __name__ == "__main__":
    palettes()
    banks = (mountain_tiles(), sprite_tiles(), ui_tiles())
    for ts in banks:
        write(f"assets/tilesets/{ts.name.lower()}.tileset.json", ts.asset())
    drawings(*banks)
    sprites()
    mountain()
    overlays()
    music()
    sounds()
    print("assets written")
