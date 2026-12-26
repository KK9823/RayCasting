# This file contains some general (high level) parameters that can be used to tweak the simulation
from math import pi

# screen resolution
width = 1200
height = 600

# camera settings
fov = pi/3
rays = 600

framerate = 60

# brightness of east/west facing walls compared to north/south ones (1 = no difference)
# makes corners easier to see
side_shade = 0.75

# mouse look: radians turned per pixel of mouse movement
mouse_sens = 0.003

# looking up/down: the furthest the view can slide up or down, in pixels
# higher lets you look further, but the picture gets more stretched (400 is about 21 degrees)
max_look = 400

# fog: distant walls, floor and ceiling fade into this colour
fog_color = (90, 100, 115)
fog_density = 0.15      # higher = thicker fog (things fade out closer to the camera)

# head bob: how far (in pixels) the view moves up and down while walking (more when sprinting)
head_bob = 6

# lighting (lamps are "L" in the map)
ambient_light = 0.35        # brightness where no lamp reaches, 0 = black, 1 = fully lit
lamp_brightness = 0.75      # how much a lamp adds right underneath it
lamp_radius = 3.5           # how far a lamp's light reaches, in tiles
lamp_color = (255, 225, 175)    # tint of brightly lit areas
fog_dimming = 0.4           # the fog is this bright compared to fog_color, so it doesn't glow in the dark

# camera height above the floor, in tiles (0 = floor, 1 = ceiling)
eye_height = 0.5
crouch_height = 0.25
# jumping: how high (in tiles) and how fast the player falls back down (tiles per second squared)
# keep eye_height + jump_height below 1, or the player's head would go through the ceiling
jump_height = 0.3
gravity = 6

# crosshair: length of each arm in pixels
crosshair_size = 7

# sound volumes, 0 to 1
sound_volume = 0.6      # footsteps, doors, bumps
ambient_volume = 0.25   # background hum

# Map
# " " = empty, "C" = player start, 1-9 = wall types (each uses assets/wall_<digit>.png),
# "B" = barrel, "L" = hanging lamp, "D" = door (needs walls on both sides of it)
raw_map = [
    "111111111111111111111111111111111111",
    "111111111111111    111111     111111",
    "11111111111   B     111   L        1",
    "11111111    L       L       11 L B 1",
    "11111                        1     1",
    "11   L        222     1111      1111",
    "11 C    1     222     1            1",
    "11    B       222     D     11     1",
    "11111D1111  L         1  L  11  L  1",
    "11111 1111         B 11     11     1",
    "11   L   1    333  L 11  11 11 11  1",
    "111           333    11  11111111  1",
    "111111        333   111       B    1",
    "111111111111111111111111111111111111"
]