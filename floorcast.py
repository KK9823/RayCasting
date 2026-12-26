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
# To keep it fast, brightness is worked out in advance: at startup, LEVELS copies of the textures
# are made, from black to full brightness. A pixel's brightness is the light at that spot times
# the fog factor of its row (see lighting.py), so each pixel is a single lookup into that table.
# The colour the fog adds only depends on the row, so it's simply added on afterwards.

import math

import numpy as np
import pygame

import config
import debug
import helpers
import lighting

LEVELS = 64             # how many steps of brightness the textures are prepared with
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
        assert self.tex_size >= lighting.PATCHES, "floor/ceiling textures can't be smaller than the light map's patches"
        self.tex_bits = self.tex_size.bit_length() - 1      # 64 -> 6

        # A third, plain grey "texture" is used for both when textures are off
        plain = np.full_like(floor, PLAIN_BRIGHTNESS)

        # The lookup table: [floor, ceiling or plain][brightness level][x][y] -> colour (packed into
        # one number), flattened into one long list so a single number picks any entry.
        # One table for lighting on (with the lamps' tint) and one for off.
        brightness = np.linspace(0, 1, LEVELS)
        self.tables = {}
        for lamps_on in (True, False):
            tint = lighting.light_color(brightness, lamps_on)[:, None, None, :]
            table = np.stack([tex[None] * tint for tex in (floor, ceiling, plain)])
            self.tables[lamps_on] = helpers.pack_colors(table, self.surface).ravel()
        self.level_size = self.tex_size * self.tex_size     # entries per (texture, brightness level)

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

        # (surfarray is indexed [x, y], ours is [y, x], so .T swaps them)
        pygame.surfarray.pixels2d(self.surface).T[:] = self.pixels(player, dist, fog, is_floor)
        pygame.transform.scale(self.surface, (config.width, config.height), screen)

    # The colour of every pixel, as an array [y, x]
    def pixels(self, player, dist, fog, is_floor):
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
        world_x = world_x.astype(np.int32)
        world_y = world_y.astype(np.int32)
        index = ((world_x & (n - 1)) << self.tex_bits) + (world_y & (n - 1))

        # Brightness level of each pixel: light * fog factor. Without lighting it's just one per row
        level = (fog * (LEVELS - 1)).astype(np.float32)[:, None]
        if debug.flags["lighting"]:
            level = level * self.light(player.light_map, world_x, world_y)
        index += (level + 0.5).astype(np.int32) * self.level_size

        # Which part of the table each row uses: floor, ceiling or plain
        texture = np.where(is_floor, 0, 1) if debug.flags["textures"] else np.full(self.h, 2)
        index += (texture * LEVELS * self.level_size).astype(np.int32)[:, None]

        # One lookup per pixel gets its colour. Then add the fog: light and fog never add up to
        # more than 255, so the packed colours can be added directly without spilling over
        # from one colour into the next
        colors = self.tables[debug.flags["lighting"]].take(index)
        colors += helpers.pack_colors(lighting.fog_color(fog, debug.flags["lighting"]), self.surface)[:, None]
        return colors

    # Looks up the light at each pixel's spot (positions are in texture pixels)
    def light(self, light_map, world_x, world_y):
        shift = self.tex_bits - lighting.PATCH_BITS     # texture pixels -> light map patches
        # Pixels next to the horizon can be beyond the edge of the map
        patch_x = np.clip(world_x >> shift, 0, light_map.w - 1)
        patch_y = np.clip(world_y >> shift, 0, light_map.h - 1)
        return light_map.flat.take(patch_y * light_map.w + patch_x)
