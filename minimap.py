# Minimap drawing functions

import pygame
import helpers

TILE = 8

# These are created the first time the minimap is drawn (pygame must be initialised first),
# then reused every frame
_tiles_surf = None
_label_surf = None


# Draws the walls of the map onto a surface once, since the map never changes.
# Each wall type is drawn in the average colour of its texture, so the minimap matches
# the 3D view (and custom textures get a matching colour automatically).
def _make_tiles_surf(map, textures):
    colors = {}
    for wall_type, image in textures.items():
        colors[wall_type] = pygame.transform.average_color(image)[:3]

    surf = pygame.Surface((len(map[0]) * TILE, len(map) * TILE))
    for ri, row in enumerate(map):
        for ci, val in enumerate(row):
            if val == 0 or val == helpers.DOOR:
                color = (10, 10, 10)                    # empty (doors are drawn each frame): black
            else:
                color = colors.get(val, (80, 80, 80))   # wall: texture colour, grey if no texture
            pygame.draw.rect(surf, color, (ci*TILE, ri*TILE, TILE, TILE))
    return surf


# Pretty self-explanatory function name, draws the minimap
def draw_minimap(screen, player):
    global _tiles_surf, _label_surf
    if _tiles_surf is None:
        _tiles_surf = _make_tiles_surf(player.map, player.textures)
        _label_surf = helpers.make_outlined_text("minimap", pygame.font.SysFont(None, 24))

    # Draw map
    screen.blit(_tiles_surf, (0, 0))

    # Calculate player position
    px = player.x * TILE
    py = player.y * TILE

    # Draw rays, reusing the hit points the player already worked out when drawing the walls
    for hx, hy in player.hits.tolist():
        pygame.draw.line(
            screen,
            (0, 255, 0),            # ray color (green)
            (px, py),               # player position
            (hx * TILE, hy * TILE), # hit position, converted to minimap scale
            1                       # thickness
        )

    # Doors: a line through the middle of the tile, as long as the part that's still closed
    for door in player.doors.values():
        closed = 1 - door.open
        if closed <= 0:
            continue
        color = (120, 135, 170)
        if door.horizontal:
            y = (door.y + 0.5) * TILE
            pygame.draw.line(screen, color, ((door.x + door.open) * TILE, y), ((door.x + 1) * TILE - 1, y), 2)
        else:
            x = (door.x + 0.5) * TILE
            pygame.draw.line(screen, color, (x, (door.y + door.open) * TILE), (x, (door.y + 1) * TILE - 1), 2)

    # Sprites as small dots: lamps pale yellow, anything else (barrels) yellow-brown
    for sx, sy, name in player.sprites:
        color = (255, 245, 170) if name == "lamp" else (230, 170, 60)
        pygame.draw.circle(screen, color, (sx * TILE, sy * TILE), 2)

    pygame.draw.circle(screen, (255, 0, 0), (px, py), 3)

    # minimap label, centred 5 pixels below the minimap
    text_x = _tiles_surf.get_width() / 2 - _label_surf.get_width() / 2
    text_y = _tiles_surf.get_height() + 5
    screen.blit(_label_surf, (text_x - 1, text_y - 1))
