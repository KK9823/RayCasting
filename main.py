import pygame
from sys import exit

import config
import debug
import doors
from player import Player
import helpers
import minimap
import textures

pygame.init()

# Setting up the screen and clock
screen = pygame.display.set_mode((config.width, config.height))
clock = pygame.time.Clock()

# Create surfaces and rectangles for floor and ceiling, with and without fog (debug key 5)
ceiling = {fog: helpers.make_surfs_and_rects(False, fog) for fog in (True, False)}
floor = {fog: helpers.make_surfs_and_rects(True, fog) for fog in (True, False)}

# Process the map and create player object
map, player_pos, sprites = helpers.process_map(config.raw_map)
px, py = player_pos
px += 0.5; py += 0.5                #put the player in the middle of the tile
wall_textures = textures.load_textures()    # creates assets/wall_*.png the first time
sprite_images = textures.load_sprites()     # creates assets/sprite_*.png the first time
map_doors = doors.find_doors(map)
player = Player(px, py, screen, map, 0, config.fov, config.rays, wall_textures, sprites, sprite_images, map_doors)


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
        # E opens or closes the door in front of the player
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_e:
            doors.interact(map_doors, player)
        # Debug keys: 1-6 toggle effects, H shows the list
        elif event.type == pygame.KEYDOWN:
            debug.handle_key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and not mouse_locked:
            mouse_locked = set_mouse_locked(True)
        # Also free the mouse when switching to another window (e.g. alt-tab)
        elif event.type == pygame.WINDOWFOCUSLOST:
            mouse_locked = set_mouse_locked(False)

    mouse_dx = pygame.mouse.get_rel()[0] if mouse_locked else 0

    # Draw ceiling and floor
    helpers.draw_surfs_and_rects(screen, ceiling[debug.flags["fog"]])
    helpers.draw_surfs_and_rects(screen, floor[debug.flags["fog"]])

    # Doors slide open/closed, then the player moves and draws the view
    doors.update(map_doors, dt, player)
    player.update(dt, mouse_dx)
    if debug.flags["minimap"]:
        minimap.draw_minimap(screen, player)

    # "(E) Open Door" when looking at a door within reach
    doors.draw_prompt(screen, map_doors, player)

    # FPS counter, and the list of debug keys if H was pressed
    debug.draw(screen, clock, dt)

    pygame.display.update()

    # Time since last frame in seconds, capped so a long stall (e.g. dragging the window)
    # doesn't make the player jump a big distance
    dt = min(clock.tick(config.framerate) / 1000, 0.05)