# Minimap drawing functions

import pygame

TILE = 8

# These are created the first time the minimap is drawn (pygame must be initialised first),
# then reused every frame
_tiles_surf = None
_label_surf = None


# Draws the walls of the map onto a surface once, since the map never changes
def _make_tiles_surf(map):
    surf = pygame.Surface((len(map[0]) * TILE, len(map) * TILE))
    for ri, row in enumerate(map):
        for ci, val in enumerate(row):
            color = (80, 80, 80) if val != 0 else (10, 10, 10) #grey if a wall, black otherwise
            pygame.draw.rect(surf, color, (ci*TILE, ri*TILE, TILE, TILE))
    return surf


# Renders text with a black outline onto its own (transparent) surface
def _make_outlined_text(text, font):
    outline = font.render(text, True, (0, 0, 0))
    main = font.render(text, True, (255, 255, 255))

    surf = pygame.Surface((main.get_width() + 2, main.get_height() + 2), pygame.SRCALPHA)
    # Outline: the text shifted 1 pixel in each direction
    for ox, oy in ((0, 1), (2, 1), (1, 0), (1, 2)):
        surf.blit(outline, (ox, oy))
    # Main text in the middle
    surf.blit(main, (1, 1))
    return surf


# Pretty self-explanatory function name, draws the minimap
def draw_minimap(screen, player):
    global _tiles_surf, _label_surf
    if _tiles_surf is None:
        _tiles_surf = _make_tiles_surf(player.map)
        _label_surf = _make_outlined_text("minimap", pygame.font.SysFont(None, 24))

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

    pygame.draw.circle(screen, (255, 0, 0), (px, py), 3)

    # minimap label, centred 5 pixels below the minimap
    text_x = _tiles_surf.get_width() / 2 - _label_surf.get_width() / 2
    text_y = _tiles_surf.get_height() + 5
    screen.blit(_label_surf, (text_x - 1, text_y - 1))
