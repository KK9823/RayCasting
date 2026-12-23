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
        self.rays = rays
        self.speed = 0.03
        self.camera_sens = 0.02
        self.radius = 0.2   # how close (in tiles) the player can get to a wall
        self.wall_width = config.width/rays

    def move(self):
        keys = pygame.key.get_pressed()

        speed = self.speed*2 if keys[pygame.K_LSHIFT] else self.speed
        angle = 0

        # Player Movements
        if keys[pygame.K_w] and keys[pygame.K_s]:
            if keys[pygame.K_a] and keys[pygame.K_d]:
                speed = 0
            elif keys[pygame.K_a]:
                angle = self.angle + math.pi / 2
            elif keys[pygame.K_d]:
                angle = self.angle - math.pi / 2
            else:
                speed = 0

        elif keys[pygame.K_w]:
            if keys[pygame.K_a] and keys[pygame.K_d]:
                angle = self.angle
            elif keys[pygame.K_a]:
                angle = self.angle + math.pi/4
            elif keys[pygame.K_d]:
                angle = self.angle - math.pi/4
            else:
                angle = self.angle

        elif keys[pygame.K_s]:
            if keys[pygame.K_a] and keys[pygame.K_d]:
                angle = self.angle + math.pi
            elif keys[pygame.K_a]:
                angle = self.angle + math.pi * 3/4
            elif keys[pygame.K_d]:
                angle = self.angle - math.pi * 3/4
            else:
                angle = self.angle + math.pi

        else:
            if keys[pygame.K_a] and keys[pygame.K_d]:
                speed = 0
            elif keys[pygame.K_a]:
                angle = self.angle + math.pi / 2
            elif keys[pygame.K_d]:
                angle = self.angle - math.pi / 2
            else:
                speed = 0

        new_x = self.x + speed * math.cos(angle)
        new_y = self.y - speed * math.sin(angle)

        # Only move the player if the new position in any direction is NOT a wall
        if not helpers.collides(new_x, self.y, self.map, self.radius):
            self.x = new_x
        if not helpers.collides(self.x, new_y, self.map, self.radius):
            self.y = new_y

        # Camera movements
        if keys[pygame.K_LEFT]:
            self.angle += self.camera_sens
        elif keys[pygame.K_RIGHT]:
            self.angle -= self.camera_sens

    def make_rays(self):
        start = self.angle + self.fov/2
        diff = self.fov / self.rays
        ray_angles = [0.0] * self.rays
        for i in range(self.rays):
            ray_angles[i] = start - i*diff

        return ray_angles

    def draw_walls(self):
        lst = self.make_rays()
        prev_side = None
        prev_tile = None

        for i, ray in enumerate(lst):
            d, hx, hy, side, tile_x, tile_y = helpers.calc_dist(self.x, self.y, ray, self.map)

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
            brightness = max(0, min(255, brightness))

            # Draw the rectangle
            top = (config.height - h) // 2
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
                    (x0, (config.height - h) / 2),
                    (x0, (config.height + h) / 2),
                    1
                )

            # else, draw black strips on top and bottom (as borders)
            else:
                # Top strip
                pygame.draw.line(
                    self.screen,
                    (0, 0, 0),
                    (x0, (config.height - h) / 2),
                    (x1, (config.height - h) / 2),
                    1
                )

                # Bottom strip
                pygame.draw.line(
                    self.screen,
                    (0, 0, 0),
                    (x0, (config.height + h) / 2),
                    (x1, (config.height + h) / 2),
                    1
                )

            prev_side = side
            prev_tile = (tile_x, tile_y)

    def update(self):
        self.angle %= 2 * math.pi
        self.move()
        self.draw_walls()
