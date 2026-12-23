import pygame
from sys import exit

import config
from player import Player
import helpers
import minimap
import textures

pygame.init()

# Setting up the screen and clock
screen = pygame.display.set_mode((config.width, config.height))
clock = pygame.time.Clock()

# Create surfaces and rectangles for floor and ceiling
ceiling = helpers.make_surfs_and_rects()
floor = helpers.make_surfs_and_rects(True)

# Process the map and create player object
map, player_pos = helpers.process_map(config.raw_map)
px, py = player_pos
px += 0.5; py += 0.5                #put the player in the middle of the tile
wall_textures = textures.load_textures()  # creates assets/wall_*.png the first time
player = Player(px, py, screen, map, 0, config.fov, config.rays, wall_textures)


# Mouse look: when locked, the cursor is hidden and kept inside the window,
# and pygame reports how far the mouse moved each frame
def set_mouse_locked(locked):
    pygame.mouse.set_visible(not locked)
    pygame.event.set_grab(locked)
    pygame.mouse.get_rel()  # throw away any movement from before the change, so the camera doesn't jump
    return locked


mouse_locked = set_mouse_locked(True)

dt = 0
while True:
    # "empty" the screen at the start of every frame
    screen.fill((0, 0, 0))

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            exit()

        # Esc frees the mouse, clicking in the window locks it again
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            mouse_locked = set_mouse_locked(False)
        elif event.type == pygame.MOUSEBUTTONDOWN and not mouse_locked:
            mouse_locked = set_mouse_locked(True)
        # Also free the mouse when switching to another window (e.g. alt-tab)
        elif event.type == pygame.WINDOWFOCUSLOST:
            mouse_locked = set_mouse_locked(False)

    mouse_dx = pygame.mouse.get_rel()[0] if mouse_locked else 0

    # Draw ceiling and floor
    helpers.draw_surfs_and_rects(screen, ceiling)
    helpers.draw_surfs_and_rects(screen, floor)

    # Call update method on player and draw the minimap
    player.update(dt, mouse_dx)
    minimap.draw_minimap(screen, player)

    pygame.display.update()

    # Time since last frame in seconds, capped so a long stall (e.g. dragging the window)
    # doesn't make the player jump a big distance
    dt = min(clock.tick(config.framerate) / 1000, 0.05)