# Ray casting with numpy: finds what every ray hits, all at once
#
# Walls only ever lie along the grid lines of the map (x = 0, 1, 2... and y = 0, 1, 2...).
# So instead of stepping each ray through the map tile by tile, this works out where every ray
# crosses every grid line, throws away the crossings that don't enter a wall tile, and keeps
# the closest one that's left. A door is one more line, through the middle of its tile.
# This is more arithmetic than stepping, but numpy does it on whole arrays in one go, which is
# many times faster than a Python loop over the rays.

import math

import numpy as np

import helpers


class RayCaster:
    # map: from helpers.process_map(), doors: {(tile x, tile y): Door} from doors.find_doors()
    def __init__(self, map, doors):
        self.doors = list(doors.values())

        # The map as an array [y, x], with one extra tile of wall all the way around it,
        # so rays can never leave it. (Tile (x, y) is at grid[y + 1, x + 1])
        h, w = len(map), max(len(row) for row in map)
        self.grid = np.ones((h + 2, w + 2), dtype=np.int32)
        for y, row in enumerate(map):
            self.grid[y + 1, 1:len(row) + 1] = row

        # Doors aren't solid tiles: rays can pass through the open part
        self.solid = (self.grid != 0) & (self.grid != helpers.DOOR)

    # The map value of each tile (tile_x and tile_y are arrays)
    def tiles_at(self, tile_x, tile_y):
        return self.grid[tile_y + 1, tile_x + 1]

    # Casts a ray from (x, y) at every angle. Returns arrays with one entry per ray:
    # distance, hit x, hit y, side (0 = the face runs along y, 1 = along x), tile x, tile y
    def cast(self, x, y, angles):
        dx = np.cos(angles)
        dy = -np.sin(angles)
        # Avoid dividing by zero for rays exactly along the grid
        dx[dx == 0] = 1e-12
        dy[dy == 0] = 1e-12

        # Closest wall on the lines x = 0, 1, 2... and on the lines y = 0, 1, 2...
        dist, tile_x, tile_y = self._closest(self.solid, x, y, dx, dy)
        dist_y, tile_y2, tile_x2 = self._closest(self.solid.T, y, x, dy, dx)

        # Use whichever of the two is closer
        side = (dist_y <= dist).astype(np.int32)
        dist = np.where(side, dist_y, dist)
        tile_x = np.where(side, tile_x2, tile_x)
        tile_y = np.where(side, tile_y2, tile_y)

        # Any door panel that is closer still
        for door in self.doors:
            if door.horizontal:
                t = (door.y + 0.5 - y) / dy     # distance to the panel's line
                pos = x + dx * t - door.x       # where along the panel it crosses, 0..1
            else:
                t = (door.x + 0.5 - x) / dx
                pos = y + dy * t - door.y
            # Only the part from door.open to 1 is there, the rest has slid into the wall
            hit = (t >= 0) & (t < dist) & (pos >= door.open) & (pos <= 1)
            dist[hit] = t[hit]
            side[hit] = 1 if door.horizontal else 0
            tile_x[hit] = door.x
            tile_y[hit] = door.y

        return dist, x + dx * dist, y + dy * dist, side, tile_x, tile_y

    # The closest wall each ray hits on the grid lines a = 0, 1, 2... (a is x or y, b is the other)
    # solid is indexed [b, a]. Returns distance, tile a, tile b for each ray
    @staticmethod
    def _closest(solid, a, b, da, db):
        size_b, size_a = solid.shape
        lines = np.arange(size_a - 1)                       # 0 .. map size
        # One row per ray, one column per grid line:
        t = (lines[None, :] - a) / da[:, None]              # distance to the line
        tile_b = np.floor(b + t * db[:, None])              # which tile it crosses the line in
        tile_b = np.clip(tile_b, -1, size_b - 2).astype(np.int32)
        tile_a = lines[None, :] - (da < 0)[:, None]         # the tile behind the line, as the ray sees it

        # Ignore lines behind the player, and crossings into empty tiles
        t[(t < 0) | ~solid[tile_b + 1, tile_a + 1]] = math.inf
        best = np.argmin(t, axis=1)
        rays = np.arange(len(da))
        return t[rays, best], tile_a[rays, best], tile_b[rays, best]
