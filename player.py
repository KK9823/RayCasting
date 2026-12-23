# Player Class

import pygame
import math

import config
import helpers

class Player:
    def __init__(self, x, y, screen, map, angle=0, fov=math.pi/3, rays=600):
        self.x = x
        self.y = y
        self.screen = screen
        self.map = map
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

            # Fisheye correction
            angle_diff = ray - self.angle
            d *= math.cos(angle_diff)

            # Compute wall height
            h = helpers.calc_height(d)
            h = max(0, min(config.height, h))

            # Distance shading
            brightness = 255 * math.exp(-d * 0.15)
            # Side shading: walls hit on an x-face (east/west) are a bit darker
            if side == 0:
                brightness *= config.side_shade
            brightness = max(0, min(255, brightness))

            # Draw the rectangle
            # Whole-pixel rows: the wall covers rows top .. bottom (inclusive)
            top = (config.height - h) // 2
            bottom = top + h - 1
            self.screen.fill((brightness, brightness, brightness), (x0, top, slice_w, h))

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

            # If it is a corner, draw a black line instead (black rectangle slice)
            if is_corner:
                pygame.draw.line(
                    self.screen,
                    (0,0,0),
                    (x0, top),
                    (x0, bottom),
                    1
                )

            # else, draw black strips on top and bottom (as borders)
            else:
                # Top strip
                pygame.draw.line(
                    self.screen,
                    (0, 0, 0),
                    (x0, top),
                    (x1 - 1, top),
                    1
                )

                # Bottom strip
                pygame.draw.line(
                    self.screen,
                    (0, 0, 0),
                    (x0, bottom),
                    (x1 - 1, bottom),
                    1
                )

            prev_side = side
            prev_tile = (tile_x, tile_y)

    def update(self, dt, mouse_dx=0):
        self.angle %= 2 * math.pi
        self.move(dt, mouse_dx)
        self.draw_walls()
