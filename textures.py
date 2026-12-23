# Wall textures
#
# Each wall type in the map (the digits 1-9) uses the image assets/wall_<digit>.png.
# If an image doesn't exist yet, a simple one is drawn in code and saved there on startup,
# so you can open the PNG and replace it with your own art (it won't be overwritten).

import os
import random
import pygame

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


# Which drawing function makes the default texture for each wall type
_GENERATORS = {1: _make_brick, 2: _make_stone, 3: _make_wood}


# Makes sure every default texture exists in assets/, then loads all wall textures.
# Returns {wall type: list of 1-pixel-wide column surfaces}. Must be called after pygame.init().
def load_textures():
    os.makedirs(ASSETS_DIR, exist_ok=True)

    # Create any missing default textures (fixed seed, so they always come out the same)
    for wall_type, make in _GENERATORS.items():
        path = os.path.join(ASSETS_DIR, f"wall_{wall_type}.png")
        if not os.path.exists(path):
            pygame.image.save(make(random.Random(wall_type)), path)

    textures = {}
    for wall_type in range(1, 10):
        path = os.path.join(ASSETS_DIR, f"wall_{wall_type}.png")
        if not os.path.exists(path):
            continue
        image = pygame.image.load(path)
        if image.get_size() != (TEX_SIZE, TEX_SIZE):
            image = pygame.transform.scale(image, (TEX_SIZE, TEX_SIZE))
        if pygame.display.get_surface() is not None:
            image = image.convert()  # same pixel format as the screen, so drawing is faster
        # Cut the image into columns once, so drawing a wall slice doesn't have to
        textures[wall_type] = [image.subsurface((x, 0, 1, TEX_SIZE)) for x in range(TEX_SIZE)]
    return textures
