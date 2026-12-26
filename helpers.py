# Helper functions used in the project

import pygame
import math
import config


# How much of the original colour is left after fog at distance d: 1 = no fog, 0 = all fog
def fog_factor(d):
    return math.exp(-d * config.fog_density)


# Mixes a grey brightness (0-255) with the fog colour, f = fog_factor(distance)
def fog_mix(brightness, f):
    return tuple(int(brightness * f + c * (1 - f)) for c in config.fog_color)


# This function makes the surfaces and rectangles used for the ground and ceiling
# Called only once at the start, the surfaces and rectangles are reused every frame
# Pass in True to make floor, False for ceiling
# With fog, each band is coloured by how far away that part of the floor/ceiling is, using the
# same fog as the walls, so the floor matches the bottom of the walls standing on it.
# Without fog, they are one flat colour.
# The bands start max_look pixels beyond the edge of the screen, so there is still something
# to show when looking all the way up or down.
def make_surfs_and_rects(reverse=False, fog=True):
    max_brightness = 200
    shrink = 0.95       # each band is this much thinner than the previous one (closer to the horizon)
    horizon = config.height / 2 + config.max_look    # measured from where the bands start

    res = []
    h = config.height / 40  # height of the first (closest) band, kept as a float so shrink works
    cur = 0.0
    while cur < horizon:
        # Use whole pixel edges so bands never leave gaps or overlap
        top = round(cur)
        bottom = min(round(cur + h), round(horizon))
        if bottom > top:
            surf = pygame.Surface((config.width, bottom - top))
            if fog:
                # A wall at distance d reaches WALL_SCALE / (2d) pixels below the horizon, so the
                # floor seen r pixels below the horizon is at distance WALL_SCALE / (2r)
                r = horizon - (cur + h / 2)     # middle of this band, measured from the horizon
                dist = WALL_SCALE / (2 * max(r, 0.5))
                surf.fill(fog_mix(max_brightness, fog_factor(dist)))
            else:
                surf.fill((max_brightness,) * 3)

            if not reverse:
                rect = surf.get_rect(topleft=(0, top - config.max_look))
            else:
                rect = surf.get_rect(bottomleft=(0, config.height + config.max_look - top))
            res.append((surf, rect))

        cur += h
        h = max(1.0, h * shrink)   # never thinner than one pixel, so the loop always reaches the horizon

    return res


# Takes in a list of tuples of surfaces and rectangles and draws them on the screen
# dy moves them all down by that many pixels (for the head bob and looking up/down)
def draw_surfs_and_rects(screen, lst, dy=0):
    for surf, rect in lst:
        screen.blit(surf, rect.move(0, dy))


# Draws the ceiling and floor bands, moved down by dy pixels (head bob and looking up/down).
# At the furthest look, the head bob can leave a thin strip uncovered at the edge of the screen,
# so first fill each half with the colour of its outermost band.
def draw_floor_ceiling(screen, ceiling, floor, dy=0):
    horizon = config.height // 2 + dy
    screen.fill(ceiling[0][0].get_at((0, 0)), (0, 0, config.width, horizon))
    screen.fill(floor[0][0].get_at((0, 0)), (0, horizon, config.width, config.height - horizon))
    draw_surfs_and_rects(screen, ceiling, dy)
    draw_surfs_and_rects(screen, floor, dy)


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


# Checks whether a ray hits the panel of a door, in the door's tile.
# The panel runs through the middle of the tile; the part from 0 to door.open has slid
# into the wall, so only positions door.open .. 1 along the panel are solid.
# exit_dist is how far along the ray it leaves the tile: the panel must be hit before that.
# Returns (distance, side) if the panel is hit, otherwise None
def door_hit(door, x, y, dx, dy, exit_dist):
    if door.horizontal:
        if dy == 0: return None
        t = (door.y + 0.5 - y) / dy         # distance along the ray to the middle line y = tile + 0.5
        pos = x + dx * t - door.x           # where along the panel it crosses, 0..1
        side = 1                            # faces north/south, like a horizontal wall face
    else:
        if dx == 0: return None
        t = (door.x + 0.5 - x) / dx
        pos = y + dy * t - door.y
        side = 0
    if t < 0 or t > exit_dist:
        return None     # crosses the middle line outside this tile
    if pos < door.open or pos > 1:
        return None     # goes through the open part of the doorway
    return t, side


# Takes the start position (x,y) of a ray and the direction it will go
# Returns the distance the ray goes until it hits a wall on the map
# doors: {(tile x, tile y): Door} from doors.find_doors(); without it, doors are solid tiles
def calc_dist(x, y, angle, map, doors=None):
    dx = math.cos(angle)
    dy = -math.sin(angle)

    map_x = int(x)
    map_y = int(y)

    delta_dist_x = abs(1 / dx) if dx != 0 else float('inf')
    delta_dist_y = abs(1 / dy) if dy != 0 else float('inf')

    if dx < 0:
        step_x = -1
        side_dist_x = (x - map_x) * delta_dist_x
    else:
        step_x = 1
        side_dist_x = (map_x + 1 - x) * delta_dist_x

    if dy < 0:
        step_y = -1
        side_dist_y = (y - map_y) * delta_dist_y
    else:
        step_y = 1
        side_dist_y = (map_y + 1 - y) * delta_dist_y

    # Standing in a doorway: the ray might hit the door panel in the starting tile
    if doors and (map_x, map_y) in doors:
        hit = door_hit(doors[(map_x, map_y)], x, y, dx, dy, min(side_dist_x, side_dist_y))
        if hit:
            dist, side = hit
            return dist, x + dx * dist, y + dy * dist, side, map_x, map_y

    while True:
        if side_dist_x < side_dist_y:
            side_dist_x += delta_dist_x
            map_x += step_x
            side = 0
        else:
            side_dist_y += delta_dist_y
            map_y += step_y
            side = 1

        if doors and (map_x, map_y) in doors:
            # A door tile: the ray only stops if it hits the panel, before leaving the tile
            # (side_dist_x / side_dist_y are now the distances to this tile's far edges)
            hit = door_hit(doors[(map_x, map_y)], x, y, dx, dy, min(side_dist_x, side_dist_y))
            if hit:
                dist, side = hit
                return dist, x + dx * dist, y + dy * dist, side, map_x, map_y
        elif is_wall(map_x, map_y, map):
            break

    if side == 0:
        dist = side_dist_x - delta_dist_x
    else:
        dist = side_dist_y - delta_dist_y
    hit_x = x + dx * dist
    hit_y = y + dy * dist

    # map_x, map_y is the wall tile that was hit (used to find wall corners)
    return dist, hit_x, hit_y, side, map_x, map_y


# How many pixels tall a wall 1 tile high looks at a distance of 1 tile.
# Worked out once at startup from the field of view: the screen's half-width covers
# tan(fov/2) tiles at distance 1, so this makes walls exactly as tall as they are wide
# (square tiles, so square textures aren't stretched) for any fov or screen size.
WALL_SCALE = (config.width / 2) / math.tan(config.fov / 2)


# Takes the distance a ray goes before it hits a wall
# Returns the height of the rectangle that should be rendered by that ray
def calc_height(dist):
    dist = max(dist, 1e-4)  # avoid dividing by zero when right up against a wall
    return int(WALL_SCALE / dist)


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