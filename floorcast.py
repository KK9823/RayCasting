# Textured floor and ceiling ("floor casting")
#
# The floor is flat, so no rays need to be cast through the map: a pixel r rows below the
# horizon always looks at the floor WALL_SCALE * eye / r tiles away (eye = how high the camera
# is above the floor), and its column says which direction. Position + distance * direction is
# the spot on the floor it sees, and the fractional part of that spot says which texture pixel
# to use. The ceiling works the same way, with the camera's distance below it (1 - eye).
#
# That's one calculation per pixel (not per column like the walls), so it's done with numpy on
# whole arrays at once, at half resolution, then scaled up.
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

FOG_LEVELS = 64         # how many steps of fog the textures are prepared with
PLAIN_BRIGHTNESS = 200  # grey of the floor and ceiling when textures are off


class FloorCaster:
    # floor_image, ceiling_image: square pygame Surfaces (one texture per map tile)
    # scale: 2 = render at half resolution in each direction
    def __init__(self, floor_image, ceiling_image, scale=2):
        self.w = config.width // scale
        self.h = config.height // scale
        self.surface = pygame.Surface((self.w, self.h))

        # Texture pixels as arrays indexed [x, y] -> (r, g, b)
        floor = pygame.surfarray.array3d(floor_image).astype(np.float32)
        ceiling = pygame.surfarray.array3d(ceiling_image).astype(np.float32)
        self.tex_size = floor.shape[0]
        # Texture positions are found with a bit mask, which needs a power-of-two size (e.g. 64)
        assert self.tex_size & (self.tex_size - 1) == 0, "floor/ceiling textures must be 2^n pixels wide"
        self.tex_bits = self.tex_size.bit_length() - 1      # 64 -> 6

        # The lookup table: [floor or ceiling][fog level][x][y] -> colour (packed into one number),
        # flattened into one long list so a single number picks any entry
        levels = np.linspace(0, 1, FOG_LEVELS, dtype=np.float32)[:, None, None, None]  # 0 = all fog, 1 = none
        table = np.stack([helpers.apply_fog(tex[None], levels) for tex in (floor, ceiling)])
        self.table = helpers.pack_colors(table, self.surface).ravel()
        self.level_size = self.tex_size * self.tex_size     # entries per (texture, fog level)

        # Things that never change, worked out once:
        # how far right of the view direction each column looks, at a distance of 1
        cols = (np.arange(self.w) + 0.5) * scale
        self.side = (cols - config.width / 2) / helpers.WALL_SCALE
        # the screen row in the middle of each low-resolution row
        self.row_centres = (np.arange(self.h) + 0.5) * scale

    def draw(self, screen, player):
        # Rows below the horizon are floor, rows above are ceiling
        # (the horizon moves with the head bob and looking up/down)
        r = self.row_centres - player.horizon
        is_floor = r > 0
        # Distance for each row: the higher the camera, the further away the floor looks
        # and the closer the ceiling
        gap = np.where(is_floor, player.eye, 1 - player.eye)
        dist = helpers.WALL_SCALE * gap / np.maximum(np.abs(r), 0.5)
        fog = helpers.fog_factor(dist) if debug.flags["fog"] else np.ones_like(dist)

        if debug.flags["textures"]:
            pixels = self.textured(player, dist, fog, is_floor)
        else:
            # Plain: one colour per row
            grey = np.full((self.h, 3), PLAIN_BRIGHTNESS)
            pixels = helpers.pack_colors(helpers.apply_fog(grey, fog[:, None]), self.surface)[:, None]

        # (surfarray is indexed [x, y], ours is [y, x], so .T swaps them)
        pygame.surfarray.pixels2d(self.surface).T[:] = pixels
        pygame.transform.scale(self.surface, (config.width, config.height), screen)

    # The colour of every pixel, as an array [y, x]
    def textured(self, player, dist, fog, is_floor):
        # Direction for each column: forward + side * right (y goes down the map).
        # Not normalised on purpose: dist is the distance straight ahead (like the
        # fisheye-corrected walls), and this stretches it to the right length for each column.
        cos_a, sin_a = math.cos(player.angle), math.sin(player.angle)
        dir_x = cos_a + self.side * sin_a
        dir_y = -sin_a + self.side * cos_a

        # The spot on the floor/ceiling each pixel sees, measured in texture pixels.
        # (float32 is precise enough here, and faster than numpy's usual float64)
        n = self.tex_size
        row_dist = (dist * n).astype(np.float32)[:, None]
        world_x = player.x * n + row_dist * dir_x.astype(np.float32)
        world_y = player.y * n + row_dist * dir_y.astype(np.float32)

        # Which texture pixel: one texture per tile, so it repeats every n pixels.
        # Keeping the last bits (& 63 for 64 pixels) is the same as % 64, but faster.
        tex_x = world_x.astype(np.int32) & (n - 1)
        tex_y = world_y.astype(np.int32) & (n - 1)

        # Which part of the table each row uses: floor or ceiling, and how much fog
        level = np.rint(fog * (FOG_LEVELS - 1)).astype(np.int32)
        texture = np.where(is_floor, 0, 1).astype(np.int32)
        row_start = (texture * FOG_LEVELS + level) * self.level_size

        # One lookup per pixel gets its final colour
        return self.table.take(row_start[:, None] + (tex_x << self.tex_bits) + tex_y)
