# Lamps, and how light and fog are combined
#
# Every colour in the 3D view is worked out the same way:
#     texture * (light * fog factor) + fog colour * (1 - fog factor)
# Light is how bright that spot of the map is, from the light map below. The fog factor is how
# much of a thing's own colour still gets through at that distance (1 = no fog, 0 = all fog).
#
# The light map is worked out once at startup: every tile is split into PATCHES x PATCHES small
# squares, and for each one the ray caster checks which lamps it can see, so walls cast shadows.
# After that, lighting anything is just looking up the patch it's in.

import math

import numpy as np

import config
import debug
import helpers

PATCH_BITS = 4
PATCHES = 1 << PATCH_BITS   # patches along each side of a tile (a power of two, so 16)
LAMP_SIZE = 0.12            # lamps shine from a few points this far apart (in tiles), for soft shadow edges


# The r, g, b to multiply a texture by at the given brightness (0 to 1, a number or an array).
# With the lighting on, anything brighter than the unlit areas shifts towards the lamp colour.
def light_color(brightness, lamps_on):
    b = np.asarray(brightness, dtype=np.float32)[..., None]
    if not lamps_on:
        return b * np.ones(3, dtype=np.float32)
    warmth = np.clip((b - config.ambient_light) / max(1 - config.ambient_light, 0.01), 0, 1)
    return b * (1 + (np.array(config.lamp_color, dtype=np.float32) / 255 - 1) * warmth)


# The colour the fog adds on top, for a fog factor (a number or an array).
# With the lighting on the fog is darker, otherwise distant unlit areas would seem to glow.
def fog_color(fog, lamps_on):
    color = np.array(config.fog_color, dtype=np.float32) * (config.fog_dimming if lamps_on else 1)
    return color * (1 - np.asarray(fog, dtype=np.float32)[..., None])


class LightMap:
    # caster: a raycast.RayCaster, sprites: list of (x, y, name) from helpers.process_map()
    # Doors block light as they are now (closed, at the start of the game)
    def __init__(self, caster, sprites):
        grid_h, grid_w = caster.grid.shape
        self.h = (grid_h - 2) * PATCHES     # the grid has a tile of padding on every side
        self.w = (grid_w - 2) * PATCHES

        # How bright each patch is, indexed [y, x]
        light = np.full((self.h, self.w), config.ambient_light, dtype=np.float32)
        for x, y, name in sprites:
            if name == "lamp":
                self.add_lamp(light, caster, x, y)
        self.light = np.minimum(light, 1)
        self.flat = self.light.ravel()

    def add_lamp(self, light, caster, lamp_x, lamp_y):
        # Only the patches in the square around the lamp that its light can reach
        reach = config.lamp_radius
        x0, x1 = max(0, int((lamp_x - reach) * PATCHES)), min(self.w, math.ceil((lamp_x + reach) * PATCHES))
        y0, y1 = max(0, int((lamp_y - reach) * PATCHES)), min(self.h, math.ceil((lamp_y + reach) * PATCHES))
        x, y = np.meshgrid((np.arange(x0, x1) + 0.5) / PATCHES, (np.arange(y0, y1) + 0.5) / PATCHES)

        # Light fades smoothly to nothing at lamp_radius
        dist = np.hypot(x - lamp_x, y - lamp_y)
        falloff = np.maximum(0, 1 - (dist / reach) ** 2) ** 2
        # Skip patches inside walls and out of reach
        near = (falloff > 0) & ~caster.solid[y.astype(int) + 1, x.astype(int) + 1]
        x, y = x[near], y[near]

        # Which patches the lamp can see: cast a ray at each one, and check that it gets there
        # before hitting a wall. Averaged over a few points in the lamp, so patches that only
        # see part of it are in half shadow.
        seen = np.zeros(len(x), dtype=np.float32)
        points = [(-1, -1), (1, -1), (-1, 1), (1, 1)]
        for px, py in points:
            from_x, from_y = lamp_x + px * LAMP_SIZE, lamp_y + py * LAMP_SIZE
            wall_dist = caster.cast(from_x, from_y, np.arctan2(from_y - y, x - from_x))[0]
            seen += wall_dist >= np.hypot(x - from_x, y - from_y)

        light[y0:y1, x0:x1][near] += config.lamp_brightness * falloff[near] * seen / len(points)

    # The brightness at map positions x, y (single numbers or arrays). 1 everywhere with lighting off
    def at(self, x, y):
        x, y = np.asarray(x), np.asarray(y)
        if not debug.flags["lighting"]:
            return np.ones(x.shape, dtype=np.float32)
        patch_x = np.clip((x * PATCHES).astype(np.int32), 0, self.w - 1)
        patch_y = np.clip((y * PATCHES).astype(np.int32), 0, self.h - 1)
        return self.light[patch_y, patch_x]
