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
    for wall_type, columns in textures.items():
        image = columns[0].get_parent()     # the columns are cut from the full texture image
        colors[wall_type] = pygame.transform.average_color(image)[:3]

    surf = pygame.Surface((len(map[0]) * TILE, len(map) * TILE))
    for ri, row in enumerate(map):
        for ci, val in enumerate(row):
            if val == 0:
                color = (10, 10, 10)                    # empty: black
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
    for hx, hy in player.hits:
        pygame.draw.line(
            screen,
            (0, 255, 0),            # ray color (green)
            (px, py),               # player position
            (hx * TILE, hy * TILE), # hit position, converted to minimap scale
            1                       # thickness
        )

    # Sprites (barrels) as small yellow-brown dots
    for sx, sy, _ in player.sprites:
        pygame.draw.circle(screen, (230, 170, 60), (sx * TILE, sy * TILE), 2)

    pygame.draw.circle(screen, (255, 0, 0), (px, py), 3)

    # minimap label, centred 5 pixels below the minimap
    text_x = _tiles_surf.get_width() / 2 - _label_surf.get_width() / 2
    text_y = _tiles_surf.get_height() + 5
    screen.blit(_label_surf, (text_x - 1, text_y - 1))
