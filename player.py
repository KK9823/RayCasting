# Player Class

import pygame
import math

import config
import debug
import helpers

class Player:
    # textures: {wall type: list of texture columns} from textures.load_textures()
    # Walls with no texture (or if textures is None) are drawn as plain grey
    def __init__(self, x, y, screen, map, angle=0, fov=math.pi/3, rays=600, textures=None):
        self.x = x
        self.y = y
        self.screen = screen
        self.map = map
        self.textures = textures or {}
        self.angle = angle
        self.fov = fov
        # More rays than screen columns can't be drawn (slices would be 0 pixels wide), so cap it
        rays = min(rays, config.width)
        self.rays = rays
        self.speed = 1.8        # tiles per second (doubled while sprinting)
        self.camera_sens = 1.2  # radians per second
        self.radius = 0.2       # how close (in tiles) the player can get to a wall
        self.wall_width = config.width/rays
        self.hits = []          # where each ray hit a wall this frame (x, y), reused by the minimap

        # The ray offsets from the view direction never change, so work them out once.
        # Rays are spaced evenly across a flat screen (not evenly by angle), which keeps
        # straight walls straight at the edges of the screen.
        # Each ray goes through the centre of its slice (the + 0.5), so the image is centred
        # on the view direction even with very few rays.
        half_width = math.tan(fov / 2)
        self.ray_offsets = [math.atan(half_width * (1 - 2 * (i + 0.5) / rays)) for i in range(rays)]

    # dt is the time since the last frame in seconds, so movement speed doesn't depend on framerate
    # mouse_dx is how many pixels the mouse moved sideways since the last frame
    def move(self, dt, mouse_dx=0):
        keys = pygame.key.get_pressed()

        # +1 / -1 / 0 for each axis, opposite keys cancel out
        forward = keys[pygame.K_w] - keys[pygame.K_s]
        strafe = keys[pygame.K_a] - keys[pygame.K_d]    # left is positive (angle + pi/2)

        if forward or strafe:
            speed = self.speed * (2 if keys[pygame.K_LSHIFT] else 1) * dt
            angle = self.angle + math.atan2(strafe, forward)

            new_x = self.x + speed * math.cos(angle)
            new_y = self.y - speed * math.sin(angle)

            # Only move the player if the new position in any direction is NOT a wall
            if not helpers.collides(new_x, self.y, self.map, self.radius):
                self.x = new_x
            if not helpers.collides(self.x, new_y, self.map, self.radius):
                self.y = new_y

        # Camera movements (both arrows held cancel out)
        turn = keys[pygame.K_LEFT] - keys[pygame.K_RIGHT]
        self.angle += turn * self.camera_sens * dt

        # Mouse look (moving the mouse right turns right, like the right arrow)
        # Not multiplied by dt: the mouse movement already is the amount to turn
        self.angle -= mouse_dx * config.mouse_sens

    def make_rays(self):
        return [self.angle + offset for offset in self.ray_offsets]

    def draw_walls(self):
        lst = self.make_rays()
        prev_side = None
        prev_tile = None
        self.hits = []

        for i, ray in enumerate(lst):
            d, hx, hy, side, tile_x, tile_y = helpers.calc_dist(self.x, self.y, ray, self.map)
            self.hits.append((hx, hy))

            # Slice edges in whole pixels, so slices never leave gaps when width/rays isn't a whole number
            x0 = int(i * self.wall_width)
            x1 = int((i + 1) * self.wall_width)
            slice_w = x1 - x0

            # Fisheye correction (debug key 4 turns it off to show the fisheye effect)
            if debug.flags["fisheye_fix"]:
                angle_diff = ray - self.angle
                d *= math.cos(angle_diff)

            # Compute wall height (full_h can be taller than the screen when close to a wall)
            full_h = helpers.calc_height(d)
            h = max(0, min(config.height, full_h))

            # Side shading: walls hit on an x-face (east/west) are a bit darker
            shade = config.side_shade if (side == 0 and debug.flags["side_shading"]) else 1.0
            # Fog: how much of the wall's own colour is left at this distance (1 = all of it)
            f = helpers.fog_factor(d) if debug.flags["fog"] else 1.0

            # Whole-pixel rows: the wall covers rows top .. bottom (inclusive)
            top = (config.height - h) // 2
            bottom = top + h - 1
            rect = (x0, top, slice_w, h)

            columns = self.textures.get(helpers.wall_type(tile_x, tile_y, self.map))
            if columns and debug.flags["textures"]:
                # Textured wall: draw the matching texture column, then
                # colour = texture * (shade * f) + fog colour * (1 - f)
                self.draw_texture_column(columns, side, ray, hx, hy, full_h, x0, slice_w)
                if shade * f < 1:
                    m = int(255 * shade * f)
                    self.screen.fill((m, m, m), rect, special_flags=pygame.BLEND_MULT)
                if f < 1:
                    fog = tuple(int(c * (1 - f)) for c in config.fog_color)
                    self.screen.fill(fog, rect, special_flags=pygame.BLEND_ADD)
            else:
                # No texture: plain grey rectangle, mixed with the fog colour the same way
                self.screen.fill(helpers.fog_mix(255 * shade, f), rect)

            # It is a corner if this ray hit a different face than the previous one:
            # either the wall orientation changed, or it is the same orientation but a
            # different wall line (e.g. a wall closer/further away)
            is_corner = False
            if prev_side is not None:
                if side != prev_side:
                    is_corner = True
                elif side == 0 and tile_x != prev_tile[0]:   # vertical walls lie along x = tile_x
                    is_corner = True
                elif side == 1 and tile_y != prev_tile[1]:   # horizontal walls lie along y = tile_y
                    is_corner = True

            # Black edge lines (debug key 3 turns them off)
            if debug.flags["edge_lines"]:
                self.draw_edge_lines(is_corner, x0, x1, top, bottom)

            prev_side = side
            prev_tile = (tile_x, tile_y)

    # At a corner, draws a black vertical line down the slice;
    # otherwise draws black strips along the top and bottom of the slice (as borders)
    def draw_edge_lines(self, is_corner, x0, x1, top, bottom):
        if is_corner:
            pygame.draw.line(self.screen, (0, 0, 0), (x0, top), (x0, bottom), 1)
        else:
            pygame.draw.line(self.screen, (0, 0, 0), (x0, top), (x1 - 1, top), 1)          # top strip
            pygame.draw.line(self.screen, (0, 0, 0), (x0, bottom), (x1 - 1, bottom), 1)    # bottom strip

    # Draws one slice of a textured wall: the texture column at the point the ray hit,
    # stretched to the wall's full height (full_h) and placed at x0
    def draw_texture_column(self, columns, side, ray, hx, hy, full_h, x0, slice_w):
        tex_size = len(columns)

        # Where along the wall the ray hit, from 0 to 1.
        # East/west faces run along y, north/south faces run along x.
        wall_x = (hy if side == 0 else hx) % 1

        # Flip on the faces seen "from behind" so textures are never mirrored:
        # looking west (ray going -x) or looking south (ray going +y, i.e. sin < 0)
        if (side == 0 and math.cos(ray) < 0) or (side == 1 and math.sin(ray) < 0):
            wall_x = 1 - wall_x
        tex_x = min(int(wall_x * tex_size), tex_size - 1)

        # When the wall is taller than the screen, only part of the texture is visible.
        # Work out which texture rows are on screen and scale just those, instead of
        # scaling the whole column to thousands of pixels.
        wall_top = (config.height - full_h) / 2     # can be negative (above the screen)
        px_per_row = full_h / tex_size
        row0 = max(0, math.floor(-wall_top / px_per_row))
        row1 = min(tex_size, math.ceil((config.height - wall_top) / px_per_row))
        if row1 <= row0:
            return

        part = columns[tex_x].subsurface((0, row0, 1, row1 - row0))
        part_h = round((row1 - row0) * px_per_row)
        y = math.floor(wall_top + row0 * px_per_row)
        if part_h > 0:
            self.screen.blit(pygame.transform.scale(part, (slice_w, part_h)), (x0, y))

    def update(self, dt, mouse_dx=0):
        self.angle %= 2 * math.pi
        self.move(dt, mouse_dx)
        self.draw_walls()
