# Wall textures and sprite images
#
# Each wall type in the map (the digits 1-9) uses the image assets/wall_<digit>.png,
# doors ("D") use assets/door.png and assets/door_frame.png (the sides of the doorway),
# the floor and ceiling use assets/floor.png and assets/ceiling.png,
# and each sprite (e.g. "B" = barrel) uses assets/sprite_<name>.png.
# If an image doesn't exist yet, a simple one is drawn in code and saved there on startup,
# so you can open the PNG and replace it with your own art (it won't be overwritten).

import os
import random
import pygame

import helpers

TEX_SIZE = 64   # textures are TEX_SIZE x TEX_SIZE pixels
ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


# Small random brightness change per pixel, so textures don't look flat
# (the same change on red, green and blue, so the colour itself stays the same)
def _noisy(color, rng, amount=12):
    change = rng.randint(-amount, amount)
    return tuple(max(0, min(255, c + change)) for c in color)


# 1: red bricks with grey mortar, every other row shifted by half a brick
def _make_brick(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    surf.fill((110, 105, 100))  # mortar
    brick_w, brick_h, mortar = 32, 16, 2
    for row in range(TEX_SIZE // brick_h):
        shift = (brick_w // 2) * (row % 2)
        for col in range(-1, TEX_SIZE // brick_w + 1):
            base = _noisy((150, 60, 45), rng, 15)  # each brick a slightly different red
            x = col * brick_w + shift
            y = row * brick_h
            for px in range(x + mortar, x + brick_w):
                for py in range(y + mortar, y + brick_h):
                    if 0 <= px < TEX_SIZE:
                        surf.set_at((px, py), _noisy(base, rng, 8))
    return surf


# 2: large grey stone blocks with light top/left edges and dark bottom/right edges
def _make_stone(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    block = TEX_SIZE // 2
    for bx in range(0, TEX_SIZE, block):
        for by in range(0, TEX_SIZE, block):
            base = _noisy((120, 120, 125), rng, 10)
            for px in range(bx, bx + block):
                for py in range(by, by + block):
                    surf.set_at((px, py), _noisy(base, rng, 10))
            # bevel: highlight on the top and left, shadow on the bottom and right
            pygame.draw.line(surf, (165, 165, 170), (bx, by), (bx + block - 1, by), 2)
            pygame.draw.line(surf, (165, 165, 170), (bx, by), (bx, by + block - 1), 2)
            pygame.draw.line(surf, (60, 60, 65), (bx, by + block - 1), (bx + block - 1, by + block - 1), 2)
            pygame.draw.line(surf, (60, 60, 65), (bx + block - 1, by), (bx + block - 1, by + block - 1), 2)
    return surf


# 3: vertical wooden planks with grain lines
def _make_wood(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    plank_w = 16
    for x0 in range(0, TEX_SIZE, plank_w):
        base = _noisy((140, 95, 55), rng, 12)
        for px in range(x0, x0 + plank_w):
            # grain: some columns slightly darker, the same all the way down
            column = _noisy(base, rng, 6) if rng.random() < 0.7 else tuple(c - 20 for c in base)
            for py in range(TEX_SIZE):
                surf.set_at((px, py), _noisy(column, rng, 4))
        pygame.draw.line(surf, (70, 45, 25), (x0, 0), (x0, TEX_SIZE - 1), 1)  # gap between planks
    return surf


# Metal sliding door: blue-grey panel with a dark border, rivets and a handle bar
def _make_door(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for px in range(TEX_SIZE):
        for py in range(TEX_SIZE):
            surf.set_at((px, py), _noisy((95, 105, 125), rng, 5))
    pygame.draw.rect(surf, (55, 60, 75), (0, 0, TEX_SIZE, TEX_SIZE), 4)               # border
    pygame.draw.rect(surf, (75, 82, 100), (10, 10, TEX_SIZE - 20, TEX_SIZE - 20), 2)  # inner panel
    for rx in (6, TEX_SIZE - 7):                                                       # rivets
        for ry in range(8, TEX_SIZE - 4, 12):
            pygame.draw.circle(surf, (150, 158, 175), (rx, ry), 1)
    pygame.draw.rect(surf, (45, 48, 58), (TEX_SIZE - 18, 24, 4, 16))                   # handle bar
    pygame.draw.line(surf, (130, 135, 150), (TEX_SIZE - 18, 24), (TEX_SIZE - 18, 39), 1)
    return surf


# Door frame: the sides of the doorway, plain grey metal with grooves
def _make_door_frame(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for px in range(TEX_SIZE):
        groove = px % 16 in (0, 1)
        for py in range(TEX_SIZE):
            base = (70, 72, 80) if groove else (110, 112, 120)
            surf.set_at((px, py), _noisy(base, rng, 5))
    return surf


# Floor: one grey stone slab per map tile, with dark grout along the edges
def _make_floor(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    for px in range(TEX_SIZE):
        for py in range(TEX_SIZE):
            surf.set_at((px, py), _noisy((125, 125, 120), rng, 9))
    # Slightly lighter top/left and darker bottom/right edges, so slabs look a little raised
    pygame.draw.line(surf, (145, 145, 140), (2, 2), (TEX_SIZE - 3, 2), 1)
    pygame.draw.line(surf, (145, 145, 140), (2, 2), (2, TEX_SIZE - 3), 1)
    pygame.draw.line(surf, (95, 95, 92), (2, TEX_SIZE - 3), (TEX_SIZE - 3, TEX_SIZE - 3), 1)
    pygame.draw.line(surf, (95, 95, 92), (TEX_SIZE - 3, 2), (TEX_SIZE - 3, TEX_SIZE - 3), 1)
    pygame.draw.rect(surf, (60, 60, 58), (0, 0, TEX_SIZE, TEX_SIZE), 2)   # grout (shared with neighbours)
    return surf


# Ceiling: dark wooden boards with a heavier beam along one edge of each tile
def _make_ceiling(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE))
    board = 16
    for y0 in range(0, TEX_SIZE, board):
        base = _noisy((75, 52, 34), rng, 8)
        for py in range(y0, y0 + board):
            for px in range(TEX_SIZE):
                surf.set_at((px, py), _noisy(base, rng, 4))
        pygame.draw.line(surf, (40, 27, 18), (0, y0), (TEX_SIZE - 1, y0), 1)   # gap between boards
    pygame.draw.rect(surf, (52, 35, 22), (0, 0, 6, TEX_SIZE))                   # beam
    pygame.draw.line(surf, (30, 20, 12), (6, 0), (6, TEX_SIZE - 1), 1)
    return surf


# Texture file for each map value, and the drawing function for its default image.
# helpers.DOOR is the door itself, helpers.DOOR_FRAME the sides of a doorway.
_TEXTURE_FILES = {wall_type: f"wall_{wall_type}.png" for wall_type in range(1, 10)}
_TEXTURE_FILES[helpers.DOOR] = "door.png"
_TEXTURE_FILES[helpers.DOOR_FRAME] = "door_frame.png"
_GENERATORS = {1: _make_brick, 2: _make_stone, 3: _make_wood,
               helpers.DOOR: _make_door, helpers.DOOR_FRAME: _make_door_frame}


# Sprite images are TEX_SIZE x TEX_SIZE too: the whole image stands for a 1x1 tile
# (floor to ceiling), so the barrel is drawn in the bottom middle with a transparent background
def _make_barrel(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE), pygame.SRCALPHA)   # starts fully transparent
    left, right = 16, 48        # 32 pixels wide = half a tile
    top, bottom = 20, 64        # about two thirds of a tile tall, standing on the floor
    width = right - left
    for px in range(left, right):
        # Shade across the width so it looks round: brightest a little left of centre
        t = (px - left + 0.5) / width               # 0..1 across the barrel
        roundness = 1 - abs(t - 0.4) * 1.4
        # Cut the corners so the top and bottom look curved
        edge = abs(t - 0.5) * 2                     # 0 in the middle, 1 at the sides
        inset = int(3 * edge ** 4)
        stave = (px - left) % 8 == 0                # dark line between the wooden planks
        for py in range(top + inset, bottom - inset):
            if py in range(top + 6, top + 10) or py in range(bottom - 11, bottom - 7):
                base = (140, 140, 150)              # metal hoops
            elif stave:
                base = (70, 45, 25)
            else:
                base = (150, 95, 50)                # wood
            color = tuple(max(0, min(255, int(c * (0.55 + 0.6 * roundness)))) for c in _noisy(base, rng, 6))
            surf.set_at((px, py), color + (255,))
    return surf


# Hanging lamp: a short chain from the ceiling, a metal shade and a glowing bulb
def _make_lamp(rng):
    surf = pygame.Surface((TEX_SIZE, TEX_SIZE), pygame.SRCALPHA)
    mid = TEX_SIZE // 2
    pygame.draw.rect(surf, (60, 60, 68), (mid - 1, 0, 2, 7))                    # chain
    pygame.draw.ellipse(surf, (255, 235, 150), (mid - 5, 10, 10, 8))            # bulb
    pygame.draw.ellipse(surf, (255, 252, 225), (mid - 3, 11, 6, 6))             # its bright middle
    for row in range(7):                                                        # shade, wider at the bottom
        half = 3 + row
        shine = rng.randint(-4, 4)
        pygame.draw.line(surf, (85 + shine, 90 + shine, 100 + shine), (mid - half, 6 + row), (mid + half - 1, 6 + row))
    pygame.draw.line(surf, (255, 225, 140), (mid - 9, 13), (mid + 8, 13))       # light catching the rim
    return surf


_SPRITE_GENERATORS = {"barrel": _make_barrel, "lamp": _make_lamp}


# Makes sure every default texture exists in assets/, then loads all wall textures.
# Returns {wall type: Surface}, each TEX_SIZE x TEX_SIZE. Must be called after pygame.init().
def load_textures():
    os.makedirs(ASSETS_DIR, exist_ok=True)

    # Create any missing default textures (fixed seed, so they always come out the same)
    for wall_type, make in _GENERATORS.items():
        path = os.path.join(ASSETS_DIR, _TEXTURE_FILES[wall_type])
        if not os.path.exists(path):
            pygame.image.save(make(random.Random(wall_type)), path)

    textures = {}
    for wall_type, filename in _TEXTURE_FILES.items():
        path = os.path.join(ASSETS_DIR, filename)
        if not os.path.exists(path):
            continue
        image = pygame.image.load(path)
        if image.get_size() != (TEX_SIZE, TEX_SIZE):
            image = pygame.transform.scale(image, (TEX_SIZE, TEX_SIZE))
        textures[wall_type] = image
    return textures


# Floor and ceiling images (assets/floor.png and assets/ceiling.png), made if missing.
# Returns {"floor": Surface, "ceiling": Surface}, each TEX_SIZE x TEX_SIZE
def load_floor_ceiling():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    images = {}
    for name, make in (("floor", _make_floor), ("ceiling", _make_ceiling)):
        path = os.path.join(ASSETS_DIR, name + ".png")
        if not os.path.exists(path):
            pygame.image.save(make(random.Random(name)), path)
        image = pygame.image.load(path)
        if image.get_size() != (TEX_SIZE, TEX_SIZE):
            image = pygame.transform.scale(image, (TEX_SIZE, TEX_SIZE))
        images[name] = image
    return images


# Same idea for sprites: makes sure assets/sprite_<name>.png exists, then loads it.
# Returns {name: Surface}, keeping the transparency.
def load_sprites():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    sprites = {}
    for name, make in _SPRITE_GENERATORS.items():
        path = os.path.join(ASSETS_DIR, f"sprite_{name}.png")
        if not os.path.exists(path):
            pygame.image.save(make(random.Random(name)), path)

        image = pygame.image.load(path)
        if image.get_size() != (TEX_SIZE, TEX_SIZE):
            image = pygame.transform.scale(image, (TEX_SIZE, TEX_SIZE))
        if pygame.display.get_surface() is not None:
            image = image.convert_alpha()   # makes sure it has transparency, even if the PNG doesn't
        sprites[name] = image
    return sprites
