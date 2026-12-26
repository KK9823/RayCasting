# Textured floor and ceiling ("floor casting")
#
# The floor is flat, so no rays need to be stepped through the map: a pixel r rows below the
# horizon always looks at the floor WALL_SCALE / (2r) tiles away (the camera is half a tile
# above the floor), and its column says which direction. Position + distance * direction is
# the spot on the floor it sees, and the fractional part of that spot says which texture pixel
# to use. The ceiling is the same distance above the horizon, so it reuses all of that.
#
# That's one calculation per pixel (not per column like the walls), far too many for a Python
# loop, so it's done with numpy on whole arrays at once, at half resolution, then scaled up.
#
# To keep it fast, the fog is worked out in advance: at startup, FOG_LEVELS copies of both
# textures are made, each faded into the fog colour a bit more. Fog only depends on the row
# (the distance), so each frame every pixel is a single lookup into that table.

import math

import numpy as np
import pygame

import config
import debug
import helpers

FOG_LEVELS = 64     # how many steps of fog the textures are prepared with


class FloorCaster:
    # floor_image, ceiling_image: square pygame Surfaces (one texture per map tile)
    # scale: 2 = render at half resolution in each direction
    def __init__(self, floor_image, ceiling_image, scale=2):
        self.scale = scale
        self.w = config.width // scale
        self.h = config.height // scale
        # Texture pixels as arrays indexed [x, y] -> (r, g, b)
        floor = pygame.surfarray.array3d(floor_image).astype(np.float32)
        ceiling = pygame.surfarray.array3d(ceiling_image).astype(np.float32)
        self.tex_size = floor.shape[0]
        # Texture positions are found with a bit mask, which needs a power-of-two size (e.g. 64)
        assert self.tex_size & (self.tex_size - 1) == 0, "floor/ceiling textures must be 2^n pixels wide"
        self.tex_bits = self.tex_size.bit_length() - 1      # 64 -> 6

        # The lookup table: [floor or ceiling][fog level][x][y] -> colour, flattened into one
        # long list of colours so a single number picks any entry
        fog = np.array(config.fog_color, dtype=np.float32)
        levels = np.linspace(0, 1, FOG_LEVELS, dtype=np.float32)[:, None, None, None]  # 0 = all fog, 1 = none
        table = np.stack([tex[None] * levels + fog * (1 - levels) for tex in (floor, ceiling)])
        self.table = table.reshape(-1, 3).astype(np.uint8)
        self.level_size = self.tex_size * self.tex_size     # entries per (texture, fog level)

        # Things that never change, worked out once:
        # how far right of the view direction each column looks, at a distance of 1 (shape w x 1)
        cols = (np.arange(self.w) + 0.5) * scale
        self.side = ((cols - config.width / 2) / helpers.WALL_SCALE)[:, None]
        # the screen row in the middle of each low-resolution row
        self.row_centres = (np.arange(self.h) + 0.5) * scale

        self.surface = pygame.Surface((self.w, self.h))

    def draw(self, screen, player):
        # Rows below the horizon are floor, rows above are ceiling (the horizon moves with the head bob and looking up/down)
        r = self.row_centres - player.horizon
        is_floor = r > 0
        dist = helpers.WALL_SCALE / (2 * np.maximum(np.abs(r), 0.5))     # distance for each row

        # Direction for each column: forward + side * right (y goes down the map).
        # Not normalised on purpose: dist is the distance straight ahead (like the
        # fisheye-corrected walls), and this stretches it to the right length for each column.
        cos_a, sin_a = math.cos(player.angle), math.sin(player.angle)
        dir_x = cos_a + self.side * sin_a       # shape (w, 1)
        dir_y = -sin_a + self.side * cos_a

        # The spot on the floor/ceiling each pixel sees (shape w x h)
        world_x = player.x + dir_x * dist[None, :]
        world_y = player.y + dir_y * dist[None, :]

        # Which texture pixel: the fractional part of the position, one texture per tile.
        # Multiplying by the texture size and keeping the last bits (& 63 for 64 pixels) is the
        # same as (position % 1) * 64, but much faster than % on decimals in numpy.
        n = self.tex_size
        tex_x = (world_x * n).astype(np.int32) & (n - 1)
        tex_y = (world_y * n).astype(np.int32) & (n - 1)

        # Which part of the table each row uses: floor or ceiling, and how much fog
        # (same fog as the walls, from the row's distance)
        if debug.flags["fog"]:
            f = np.exp(-dist * config.fog_density)
        else:
            f = np.ones_like(dist)
        level = np.rint(f * (FOG_LEVELS - 1)).astype(np.int32)
        texture = np.where(is_floor, 0, 1)
        row_start = (texture * FOG_LEVELS + level) * self.level_size

        # One lookup per pixel gets its final colour
        index = row_start[None, :] + (tex_x << self.tex_bits) + tex_y
        pixels = self.table[index]

        pygame.surfarray.blit_array(self.surface, pixels)
        screen.blit(pygame.transform.scale(self.surface, (config.width, config.height)), (0, 0))
