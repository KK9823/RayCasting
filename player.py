# Player Class

import pygame
import math

import config
import debug
import helpers
import sound

class Player:
    # textures: {wall type: list of texture columns} from textures.load_textures()
    # Walls with no texture (or if textures is None) are drawn as plain grey
    # sprites: list of (x, y, name) from helpers.process_map()
    # sprite_images: {name: list of image columns} from textures.load_sprites()
    # doors: {(tile x, tile y): Door} from doors.find_doors()
    def __init__(self, x, y, screen, map, angle=0, fov=math.pi/3, rays=600, textures=None,
                 sprites=None, sprite_images=None, doors=None):
        self.x = x
        self.y = y
        self.screen = screen
        self.map = map
        self.textures = textures or {}
        self.sprites = sprites or []
        self.doors = doors or {}
        self.sprite_images = sprite_images or {}
        # For each sprite image, which columns have nothing in them (fully transparent),
        # so drawing can skip them
        self.sprite_empty_cols = {name: [col.get_bounding_rect().width == 0 for col in cols]
                                  for name, cols in self.sprite_images.items()}
        self.angle = angle
        self.fov = fov
        # More rays than screen columns can't be drawn (slices would be 0 pixels wide), so cap it
        rays = min(rays, config.width)
        self.rays = rays
        self.speed = 1.8        # tiles per second (doubled while sprinting)
        self.camera_sens = 1.2  # radians per second
        self.radius = 0.2       # how close (in tiles) the player can get to a wall
        self.sprite_radius = 0.25   # sprites (barrels) are solid circles this big
        self.wall_width = config.width/rays
        self.hits = []          # where each ray hit a wall this frame (x, y), reused by the minimap
        self.zbuffer = []       # distance to the wall in each slice this frame, so sprites can hide behind walls

        # Head bob and footsteps
        self.step_phase = 0.0   # goes up as the player walks; one step every pi
        self.bob_amount = 0.0   # 0..1, eases in when walking and out when stopping
        self.bob = 0            # how many pixels the view is moved down this frame
        self.look = 0.0         # looking up/down: pixels the view is moved down (positive = looking up)
        self.horizon = config.height / 2    # screen row of the horizon (moves with the bob and look)
        self.was_blocked = False            # walked into something last frame (for the bump sound)
        self.bump_cooldown = 0.0

        # The ray offsets from the view direction never change, so work them out once.
        # Rays are spaced evenly across a flat screen (not evenly by angle), which keeps
        # straight walls straight at the edges of the screen.
        # Each ray goes through the centre of its slice (the + 0.5), so the image is centred
        # on the view direction even with very few rays.
        half_width = math.tan(fov / 2)
        self.ray_offsets = [math.atan(half_width * (1 - 2 * (i + 0.5) / rays)) for i in range(rays)]

    # dt is the time since the last frame in seconds, so movement speed doesn't depend on framerate
    # mouse_dx, mouse_dy: how many pixels the mouse moved right and down since the last frame
    def move(self, dt, mouse_dx=0, mouse_dy=0):
        self.angle %= 2 * math.pi
        self.bump_cooldown = max(0.0, self.bump_cooldown - dt)
        keys = pygame.key.get_pressed()

        # +1 / -1 / 0 for each axis, opposite keys cancel out
        forward = keys[pygame.K_w] - keys[pygame.K_s]
        strafe = keys[pygame.K_a] - keys[pygame.K_d]    # left is positive (angle + pi/2)
        sprinting = keys[pygame.K_LSHIFT]

        moved = 0.0
        if forward or strafe:
            speed = self.speed * (2 if sprinting else 1) * dt
            angle = self.angle + math.atan2(strafe, forward)

            new_x = self.x + speed * math.cos(angle)
            new_y = self.y - speed * math.sin(angle)
            old_x, old_y = self.x, self.y

            # Only move the player if the new position in any direction is NOT blocked
            if not self.blocked(new_x, self.y):
                self.x = new_x
            if not self.blocked(self.x, new_y):
                self.y = new_y

            moved = math.hypot(self.x - old_x, self.y - old_y)
            self.check_bump(speed, moved)
        else:
            self.was_blocked = False

        self.update_bob(dt, moved, sprinting)

        # Camera movements (both arrows held cancel out)
        turn = keys[pygame.K_LEFT] - keys[pygame.K_RIGHT]
        self.angle += turn * self.camera_sens * dt

        # Mouse look (moving the mouse right turns right, like the right arrow)
        # Not multiplied by dt: the mouse movement already is the amount to turn
        self.angle -= mouse_dx * config.mouse_sens

        # Looking up/down slides the whole picture instead of really tilting the camera
        # ("y-shearing"), so walls stay vertical. WALL_SCALE turns radians into pixels (at the
        # middle of the screen), so it feels as fast as turning left/right.
        look = (keys[pygame.K_UP] - keys[pygame.K_DOWN]) * self.camera_sens * dt
        look -= mouse_dy * config.mouse_sens    # moving the mouse down (positive) looks down
        self.look += look * helpers.WALL_SCALE
        self.look = max(-config.max_look, min(config.max_look, self.look))

        self.horizon = config.height / 2 + self.view_shift()

    # How many whole pixels the picture is moved down this frame (head bob + looking up/down)
    def view_shift(self):
        return self.bob + round(self.look)

    # Bump sound when walking straight into something (not when sliding along a wall),
    # only once per bump and not more than every 0.4 seconds
    def check_bump(self, speed, moved):
        blocked = speed > 0 and moved < speed * 0.3
        if blocked and not self.was_blocked and self.bump_cooldown <= 0:
            sound.play("bump")
            self.bump_cooldown = 0.4
        self.was_blocked = blocked

    # Head bob and footsteps: driven by the distance actually walked, so walking into a wall
    # doesn't bob, and sprinting bobs faster. The view dips sharply each time a foot lands
    # (that's when the footstep plays) and rises smoothly in between.
    def update_bob(self, dt, moved, sprinting):
        steps_per_tile = 1.2
        old_step = int(self.step_phase / math.pi)
        self.step_phase += moved * steps_per_tile * math.pi
        if int(self.step_phase / math.pi) != old_step:
            sound.play("step_1" if old_step % 2 == 0 else "step_2", 0.7 if not sprinting else 1.0)

        # Ease the bob in while walking and out (over about a quarter second) when stopped
        target = (1.5 if sprinting else 1.0) if moved > 0 else 0.0
        self.bob_amount += (target - self.bob_amount) * min(1.0, dt * 8)

        if debug.flags["head_bob"]:
            # 0.5 at a footstep (view lowest), -0.5 half way between steps (highest)
            shape = 0.5 - abs(math.sin(self.step_phase))
            self.bob = round(shape * config.head_bob * self.bob_amount)
        else:
            self.bob = 0

    # True if the player can't stand at (x, y): inside a wall, or touching a sprite
    def blocked(self, x, y):
        if helpers.collides(x, y, self.map, self.radius, self.doors):
            return True
        min_dist = self.radius + self.sprite_radius
        for sx, sy, _ in self.sprites:
            if (x - sx) ** 2 + (y - sy) ** 2 < min_dist ** 2:
                return True
        return False

    def make_rays(self):
        return [self.angle + offset for offset in self.ray_offsets]

    def draw_walls(self):
        lst = self.make_rays()
        prev_side = None
        prev_tile = None
        prev_door = False
        self.hits = []
        self.zbuffer = []

        for i, ray in enumerate(lst):
            d, hx, hy, side, tile_x, tile_y = helpers.calc_dist(self.x, self.y, ray, self.map, self.doors)
            self.hits.append((hx, hy))

            # Slice edges in whole pixels, so slices never leave gaps when width/rays isn't a whole number
            x0 = int(i * self.wall_width)
            x1 = int((i + 1) * self.wall_width)
            slice_w = x1 - x0

            # Fisheye correction (debug key 4 turns it off to show the fisheye effect)
            # The depth buffer always keeps the corrected distance (straight ahead of the camera),
            # since that's what sprites are compared against
            perp_d = d * math.cos(ray - self.angle)
            self.zbuffer.append(perp_d)
            if debug.flags["fisheye_fix"]:
                d = perp_d

            # Compute wall height (full_h can be taller than the screen when close to a wall)
            full_h = helpers.calc_height(d)

            # Side shading: walls hit on an x-face (east/west) are a bit darker
            shade = config.side_shade if (side == 0 and debug.flags["side_shading"]) else 1.0
            # Fog: how much of the wall's own colour is left at this distance (1 = all of it)
            f = helpers.fog_factor(d) if debug.flags["fog"] else 1.0

            # Whole-pixel rows: the wall covers rows top .. bottom (inclusive), centred on the
            # horizon (which moves with the head bob and looking up/down), cut off at the edges of the screen
            wall_top = math.floor(self.horizon - full_h / 2)
            top = max(0, wall_top)
            bottom = min(config.height, wall_top + full_h) - 1
            h = bottom - top + 1
            if h <= 0:
                # Completely above or below the screen (looking far up/down): nothing to draw,
                # but remember this slice so the next one can still tell if it's a corner
                prev_side = side
                prev_tile = (tile_x, tile_y)
                prev_door = (tile_x, tile_y) in self.doors
                continue
            rect = (x0, top, slice_w, h)

            # Which texture: the wall's own, a door's, or the door frame if this wall face
            # is the side of a doorway (the tile in front of the face is a door)
            door = self.doors.get((tile_x, tile_y))
            tex_offset = 0.0
            if door:
                texture_key = helpers.DOOR
                tex_offset = door.open      # the door's picture slides along with it
            elif self.face_tile(side, ray, tile_x, tile_y) in self.doors:
                texture_key = helpers.DOOR_FRAME
            else:
                texture_key = helpers.wall_type(tile_x, tile_y, self.map)

            columns = self.textures.get(texture_key)
            if columns and debug.flags["textures"]:
                # Textured wall: draw the matching texture column, then
                # colour = texture * (shade * f) + fog colour * (1 - f)
                self.draw_texture_column(columns, side, ray, hx, hy, tile_x, tile_y, full_h, x0, slice_w, tex_offset)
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
            # Also a corner where a door meets a wall: the door is set back half a tile
            is_corner = False
            if prev_side is not None:
                if side != prev_side or (door is not None) != prev_door:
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
            prev_door = door is not None

    # The tile just in front of the wall face a ray hit (the tile the ray came from)
    def face_tile(self, side, ray, tile_x, tile_y):
        if side == 0:
            return (tile_x - (1 if math.cos(ray) > 0 else -1), tile_y)
        return (tile_x, tile_y - (1 if math.sin(ray) < 0 else -1))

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
    # tex_offset: for doors, how far the door has slid open (so the picture moves with it)
    def draw_texture_column(self, columns, side, ray, hx, hy, tile_x, tile_y, full_h, x0, slice_w, tex_offset=0.0):
        tex_size = len(columns)

        # Where along the wall the ray hit, from 0 to 1.
        # East/west faces run along y, north/south faces run along x.
        wall_x = (hy - tile_y if side == 0 else hx - tile_x) - tex_offset
        wall_x = max(0.0, min(1.0, wall_x))

        # Flip on the faces seen "from behind" so textures are never mirrored:
        # looking west (ray going -x) or looking south (ray going +y, i.e. sin < 0)
        if (side == 0 and math.cos(ray) < 0) or (side == 1 and math.sin(ray) < 0):
            wall_x = 1 - wall_x
        tex_x = min(int(wall_x * tex_size), tex_size - 1)
        self.blit_column(columns[tex_x], full_h, x0, slice_w)

    # Draws one image column stretched to full_h pixels tall, centred on the horizon, at x0.
    # Used for both walls and sprites (a sprite image covers floor to ceiling, like a wall).
    # fog: for sprites, the fog factor to apply to the column's own pixels before drawing
    # (walls apply fog to the screen afterwards instead, which would tint a sprite's transparent parts)
    def blit_column(self, column, full_h, x0, slice_w, fog=None):
        tex_size = column.get_height()

        # When the column is taller than the screen, only part of it is visible.
        # Work out which image rows are on screen and scale just those, instead of
        # scaling the whole column to thousands of pixels.
        col_top = self.horizon - full_h / 2         # can be negative (above the screen)
        px_per_row = full_h / tex_size
        row0 = max(0, math.floor(-col_top / px_per_row))
        row1 = min(tex_size, math.ceil((config.height - col_top) / px_per_row))
        if row1 <= row0:
            return

        part = column.subsurface((0, row0, 1, row1 - row0))
        part_h = round((row1 - row0) * px_per_row)
        y = math.floor(col_top + row0 * px_per_row)
        if part_h <= 0:
            return
        scaled = pygame.transform.scale(part, (slice_w, part_h))
        if fog is not None and fog < 1:
            # Same mix as the walls: colour * fog + fog colour * (1 - fog).
            # The RGB blend modes leave the transparency alone.
            m = int(255 * fog)
            scaled.fill((m, m, m), special_flags=pygame.BLEND_RGB_MULT)
            scaled.fill(tuple(int(c * (1 - fog)) for c in config.fog_color), special_flags=pygame.BLEND_RGB_ADD)
        self.screen.blit(scaled, (x0, y))

    # Draws every sprite as a flat image facing the camera ("billboard"), furthest first,
    # skipping the slices where a wall is closer than the sprite
    def draw_sprites(self):
        cos_a, sin_a = math.cos(self.angle), math.sin(self.angle)

        # Furthest first, so nearer sprites are drawn over farther ones
        order = sorted(self.sprites, key=lambda s: (s[0] - self.x) ** 2 + (s[1] - self.y) ** 2, reverse=True)
        for sx, sy, name in order:
            columns = self.sprite_images.get(name)
            if not columns:
                continue
            empty = self.sprite_empty_cols[name]
            tex_size = len(columns)

            # Sprite position relative to the camera:
            # depth = how far in front, lateral = how far to the right (y goes down the map)
            dx, dy = sx - self.x, sy - self.y
            depth = dx * cos_a - dy * sin_a
            if depth < 0.05:
                continue    # behind the camera (or right on top of it)
            lateral = dx * sin_a + dy * cos_a

            # Same projection as the walls: centre of the screen + sideways offset scaled by distance
            screen_x = config.width / 2 + lateral / depth * helpers.WALL_SCALE
            # Size like a wall 1 tile away at this distance (with the fisheye correction off,
            # use the straight-line distance, like the walls do then)
            size_dist = depth if debug.flags["fisheye_fix"] else math.hypot(dx, dy)
            size = helpers.WALL_SCALE / size_dist
            left = screen_x - size / 2
            f = helpers.fog_factor(depth) if debug.flags["fog"] else 1.0

            # The slices whose centres fall inside the sprite
            i0 = max(0, math.ceil(left / self.wall_width - 0.5))
            i1 = min(self.rays - 1, math.floor((left + size) / self.wall_width - 0.5))
            for i in range(i0, i1 + 1):
                if depth >= self.zbuffer[i]:
                    continue    # a wall is in front of the sprite here
                centre = (i + 0.5) * self.wall_width
                tex_x = min(int((centre - left) / size * tex_size), tex_size - 1)
                if empty[tex_x]:
                    continue
                x0 = int(i * self.wall_width)
                x1 = int((i + 1) * self.wall_width)
                self.blit_column(columns[tex_x], int(size), x0, x1 - x0, fog=f)

    # Draws the 3D view (walls, then sprites over them)
    def draw(self):
        self.draw_walls()
        self.draw_sprites()

    def update(self, dt, mouse_dx=0, mouse_dy=0):
        self.move(dt, mouse_dx, mouse_dy)
        self.draw()
