# Helper functions used in the project

import pygame
import math
import numpy as np
import config


# How much of the original colour is left after fog at distance d: 1 = no fog, 0 = all fog
# d can be a single number or a numpy array
def fog_factor(d):
    return np.exp(-d * config.fog_density)


# Mixes colours (an array with r, g, b as the last axis) with the fog colour, f = fog_factor(distance)
def apply_fog(rgb, f):
    return rgb * f + np.array(config.fog_color, dtype=np.float32) * (1 - f)


# Packs colours (an array with r, g, b as the last axis, 0-255) into one whole number per pixel,
# laid out the way the given surface stores them. One number per pixel is much faster to look up
# and copy than three. alpha: optional array of transparency (0-255), for surfaces that have it
def pack_colors(rgb, surface, alpha=None):
    rgb = rgb.astype(np.uint32)
    r_shift, g_shift, b_shift, a_shift = surface.get_shifts()
    packed = (rgb[..., 0] << r_shift) | (rgb[..., 1] << g_shift) | (rgb[..., 2] << b_shift)
    if alpha is not None:
        packed |= alpha.astype(np.uint32) << a_shift
    return packed


# Draws a small white cross with a black outline in the middle of the screen
def draw_crosshair(screen):
    cx, cy = config.width // 2, config.height // 2
    size = config.crosshair_size
    for color, grow in (((0, 0, 0), 1), ((255, 255, 255), 0)):
        thick = 2 + 2 * grow
        length = 2 * (size + grow)
        screen.fill(color, (cx - length // 2, cy - thick // 2, length, thick))
        screen.fill(color, (cx - thick // 2, cy - length // 2, thick, length))


# Renders white text with a black outline onto its own (transparent) surface
def make_outlined_text(text, font):
    outline = font.render(text, True, (0, 0, 0))
    main = font.render(text, True, (255, 255, 255))

    surf = pygame.Surface((main.get_width() + 2, main.get_height() + 2), pygame.SRCALPHA)
    # Outline: the text shifted 1 pixel in each direction
    for ox, oy in ((0, 1), (2, 1), (1, 0), (1, 2)):
        surf.blit(outline, (ox, oy))
    # Main text in the middle
    surf.blit(main, (1, 1))
    return surf


# Letters in the map that place a sprite, and which sprite image they use
SPRITE_LETTERS = {"B": "barrel"}

# Map value for a door tile ("D" in the map), and the texture key for the sides of a doorway
DOOR = 10
DOOR_FRAME = 11


# Process the raw map into a format we can use
# 0 = empty, 1-9 = a wall, where the digit is the wall type (which texture it uses), DOOR = a door
# Returns the map, the player's start tile, and a list of sprites as (x, y, name),
# placed in the middle of their tile (sprite tiles are empty floor in the map itself)
def process_map(raw_map):
    res = []
    sprites = []
    px = py = 0
    for ri, row in enumerate(raw_map):
        r = []
        for ci, val in enumerate(row):
            if val == " ":
                r.append(0)
            elif val in "123456789":
                r.append(int(val))
            elif val == "C":
                r.append(0)
                px = ci
                py = ri
            elif val == "D":
                r.append(DOOR)
            elif val in SPRITE_LETTERS:
                r.append(0)
                sprites.append((ci + 0.5, ri + 0.5, SPRITE_LETTERS[val]))
        res.append(r)
    return res, (px, py), sprites


# How many pixels tall a wall 1 tile high looks at a distance of 1 tile.
# Worked out once at startup from the field of view: the screen's half-width covers
# tan(fov/2) tiles at distance 1, so this makes walls exactly as tall as they are wide
# (square tiles, so square textures aren't stretched) for any fov or screen size.
WALL_SCALE = (config.width / 2) / math.tan(config.fov / 2)


# Takes a position (x, y) on the map and tells whether it is a wall
# Anything outside the map counts as a wall, so rays and the player can never leave it
# doors: if given, door tiles don't count as walls (only the door panel itself is solid,
# which collides() checks separately)
def is_wall(x,y, map, doors=None):
    ri = int(y); ci = int(x)
    if ri < 0 or ri >= len(map): return True
    if ci < 0 or ci >= len(map[ri]): return True
    if doors and (ci, ri) in doors:
        return False
    return map[ri][ci] != 0


# Returns the wall type (1-9) at a tile, or 1 for anything outside the map
def wall_type(ci, ri, map):
    if ri < 0 or ri >= len(map) or ci < 0 or ci >= len(map[ri]): return 1
    return map[ri][ci]


# Treats the player as a square of half-width radius centred on (x, y)
# Returns True if any corner of that square is inside a wall, or the square touches the
# closed part of a door panel (so the player can walk right up to a door)
def collides(x, y, map, radius, doors=None):
    if (is_wall(x - radius, y - radius, map, doors) or
            is_wall(x + radius, y - radius, map, doors) or
            is_wall(x - radius, y + radius, map, doors) or
            is_wall(x + radius, y + radius, map, doors)):
        return True
    if doors:
        for ty in range(int(y - radius), int(y + radius) + 1):
            for tx in range(int(x - radius), int(x + radius) + 1):
                door = doors.get((tx, ty))
                if door and door.blocks(x, y, radius, door.open):
                    return True
    return False