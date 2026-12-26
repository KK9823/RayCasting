# Player Class

import pygame
import math
import numpy as np

import config
import debug
import helpers
import lighting
import raycast
import sound
from textures import TEX_SIZE

class Player:
    # textures: {wall type: Surface} from textures.load_textures()
    # Walls with no texture (or if textures is None) are drawn as plain grey
    # sprites: list of (x, y, name) from helpers.process_map()
    # sprite_images: {name: Surface} from textures.load_sprites()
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
        self.caster = raycast.RayCaster(map, self.doors)
        self.light_map = lighting.LightMap(self.caster, self.sprites)
        self.angle = angle
        self.fov = fov
        # More rays than screen columns can't be drawn (slices would be 0 pixels wide), so cap it
        rays = min(rays, config.width)
        self.rays = rays
        self.speed = 1.8        # tiles per second (doubled while sprinting)
        self.camera_sens = 1.2  # radians per second
        self.radius = 0.2       # how close (in tiles) the player can get to a wall
        self.sprite_radius = 0.25   # sprites (barrels) are solid circles this big
        self.hits = np.zeros((0, 2))    # where each ray hit a wall this frame (x, y), reused by the minimap
        self.zbuffer = np.zeros(rays)   # distance to the wall in each slice this frame, so sprites can hide behind walls

        # Which columns of the screen each ray's slice covers: slice i is slice_x[i] up to slice_x[i + 1].
        # Whole pixels, so slices never leave gaps when width/rays isn't a whole number.
        self.slice_x = np.arange(rays + 1) * config.width // rays
        # And the other way around: which ray each screen column belongs to
        self.column_ray = np.repeat(np.arange(rays), np.diff(self.slice_x))

        # Texture pixels as one array: [wall type][x][y] -> (r, g, b)
        # Type 0 (and any type with no image) is plain white, which side shading, light and fog turn grey
        self.wall_pixels = np.full((helpers.DOOR_FRAME + 1, TEX_SIZE, TEX_SIZE, 3), 255, dtype=np.float32)
        for wall_type, image in self.textures.items():
            self.wall_pixels[wall_type] = pygame.surfarray.array3d(image)
        # Sprite pixels: {name: (colours [x][y] -> (r, g, b), transparency [x][y])}
        self.sprite_pixels = {name: (pygame.surfarray.array3d(image).astype(np.float32),
                                     pygame.surfarray.array_alpha(image))
                              for name, image in (sprite_images or {}).items()}

        # Jumping and crouching
        self.stand = config.eye_height  # camera height without the jump (eases down when crouching)
        self.jump_offset = 0.0          # how far off the ground the player is
        self.jump_speed = 0.0           # upwards speed, in tiles per second
        self.eye = config.eye_height    # camera height this frame, 0 = floor, 1 = ceiling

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
        middles = (np.arange(rays) + 0.5) / rays
        self.ray_offsets = np.arctan(half_width * (1 - 2 * middles))

    # dt is the time since the last frame in seconds, so movement speed doesn't depend on framerate
    # mouse_dx, mouse_dy: how many pixels the mouse moved right and down since the last frame
    def move(self, dt, mouse_dx=0, mouse_dy=0):
        self.angle %= 2 * math.pi
        self.bump_cooldown = max(0.0, self.bump_cooldown - dt)
        keys = pygame.key.get_pressed()

        # +1 / -1 / 0 for each axis, opposite keys cancel out
        forward = keys[pygame.K_w] - keys[pygame.K_s]
        strafe = keys[pygame.K_a] - keys[pygame.K_d]    # left is positive (angle + pi/2)
        crouching = keys[pygame.K_LCTRL]
        sprinting = keys[pygame.K_LSHIFT] and not crouching

        moved = 0.0
        if forward or strafe:
            speed = self.speed * (2 if sprinting else 0.5 if crouching else 1) * dt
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

        self.update_height(dt, crouching)
        # No footsteps or head bob in the air
        self.update_bob(dt, moved if self.on_ground() else 0.0, sprinting)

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

        self.horizon = config.height / 2 + self.bob + round(self.look)

    def on_ground(self):
        return self.jump_offset <= 0 and self.jump_speed <= 0

    # Called when space is pressed: start a jump, unless already in the air
    def jump(self):
        if self.on_ground():
            # The speed needed to just reach jump_height before gravity wins
            self.jump_speed = math.sqrt(2 * config.gravity * config.jump_height)

    # Moves the camera up and down for jumping and crouching.
    # This is only what you see: a jump doesn't let the player get over anything.
    def update_height(self, dt, crouching):
        # Ease between standing and crouching, like the head bob
        target = config.crouch_height if crouching else config.eye_height
        self.stand += (target - self.stand) * min(1.0, dt * 12)

        if not self.on_ground():
            # Speed changes during the frame, so use the average of its start and end
            new_speed = self.jump_speed - config.gravity * dt
            self.jump_offset += (self.jump_speed + new_speed) / 2 * dt
            self.jump_speed = new_speed
            if self.jump_offset <= 0:
                self.jump_offset = 0.0
                self.jump_speed = 0.0
                sound.play("step_1")    # landing

        # Always strictly between the floor and ceiling, whatever the config says
        self.eye = max(0.05, min(0.95, self.stand + self.jump_offset))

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

    # True if the player can't stand at (x, y): inside a wall, or touching a solid sprite
    def blocked(self, x, y):
        if helpers.collides(x, y, self.map, self.radius, self.doors):
            return True
        min_dist = self.radius + self.sprite_radius
        for sx, sy, name in self.sprites:
            if name not in helpers.NOT_SOLID and (x - sx) ** 2 + (y - sy) ** 2 < min_dist ** 2:
                return True
        return False

    # Where a wall (or sprite) of the given height in pixels starts on the screen.
    # The horizon is always level with the camera, so when the camera is higher, less of
    # the wall is above the horizon and more is below it. Can be above the screen (negative).
    def wall_top(self, full_h):
        return self.horizon - full_h * (1 - self.eye)

    # Everything here is worked out for all the rays at once: each variable is an array
    # with one entry per ray (or a table with one column per ray)
    def draw_walls(self):
        angles = self.angle + self.ray_offsets
        d, hit_x, hit_y, side, tile_x, tile_y = self.caster.cast(self.x, self.y, angles)
        self.hits = np.column_stack((hit_x, hit_y))

        # Fisheye correction (debug key 4 turns it off to show the fisheye effect)
        # The depth buffer always keeps the corrected distance (straight ahead of the camera),
        # since that's what sprites are compared against
        self.zbuffer = d * np.cos(self.ray_offsets)
        if debug.flags["fisheye_fix"]:
            d = self.zbuffer

        # Wall height (can be taller than the screen when close to a wall), and the rows it
        # covers: top .. bottom (inclusive), cut off at the edges of the screen
        full_h = (helpers.WALL_SCALE / np.maximum(d, 1e-4)).astype(np.int64)
        full_h = np.maximum(full_h, 1)
        wall_top = self.wall_top(full_h)
        first_row = np.floor(wall_top).astype(np.int64)
        top = np.maximum(0, first_row)
        bottom = np.minimum(config.height, first_row + full_h) - 1
        # Slices completely above or below the screen (looking far up/down) aren't drawn
        visible = bottom >= top
        if not visible.any():
            return

        colors = self.slice_colors(angles, d, hit_x, hit_y, side, tile_x, tile_y)

        # Only work on the rows of the screen that have any wall in them
        y0 = top[visible].min()
        y1 = bottom[visible].max() + 1
        rows = np.arange(y0, y1)[:, None]

        # Which texture row each pixel shows: tables with one row per screen row, one column per ray
        scale = TEX_SIZE / full_h
        start = (0.5 - wall_top) * scale
        tex_y = (rows.astype(np.float32) * scale.astype(np.float32) + start.astype(np.float32)).astype(np.int32)
        np.clip(tex_y, 0, TEX_SIZE - 1, out=tex_y)
        pixels = colors.take(tex_y + np.arange(self.rays, dtype=np.int32) * TEX_SIZE)
        is_wall = (rows >= top) & (rows <= bottom)

        # Copy the wall pixels to the screen, widening each ray to its slice.
        # (surfarray is indexed [x, y], ours is [y, x], so .T swaps them)
        screen = pygame.surfarray.pixels2d(self.screen).T
        np.copyto(screen[y0:y1], pixels.take(self.column_ray, axis=1),
                  where=is_wall.take(self.column_ray, axis=1))

        # Black edge lines (debug key 3 turns them off)
        if debug.flags["edge_lines"]:
            self.draw_edge_lines(screen, side, tile_x, tile_y, top, bottom, visible)

    # The colours each ray's slice is made of: one column of a texture, with side shading, light and fog.
    # Returns packed colours, TEX_SIZE for each ray, one ray after the other
    def slice_colors(self, angles, d, hit_x, hit_y, side, tile_x, tile_y):
        going_right = np.cos(angles) > 0
        going_down = np.sin(angles) < 0
        east_west = side == 0

        # Which texture: the wall's own, a door's, or the door frame if this wall face is the
        # side of a doorway (the tile in front of the face, where the ray came from, is a door)
        texture = self.caster.tiles_at(tile_x, tile_y)
        is_door = texture == helpers.DOOR
        front_x = np.where(east_west, tile_x - np.where(going_right, 1, -1), tile_x)
        front_y = np.where(east_west, tile_y, tile_y - np.where(going_down, 1, -1))
        in_doorway = self.caster.tiles_at(front_x, front_y) == helpers.DOOR
        texture = np.where(in_doorway & ~is_door, helpers.DOOR_FRAME, texture)
        if not debug.flags["textures"]:
            texture = np.zeros_like(texture)

        # Where along the wall the ray hit, from 0 to 1.
        # East/west faces run along y, north/south faces run along x.
        wall_x = np.where(east_west, hit_y - tile_y, hit_x - tile_x)
        # A door's picture slides along with it
        for door in self.caster.doors:
            wall_x[is_door & (tile_x == door.x) & (tile_y == door.y)] -= door.open
        wall_x = np.clip(wall_x, 0, 1)
        # Flip on the faces seen "from behind" (looking west or south), so textures are never mirrored
        wall_x = np.where(np.where(east_west, ~going_right, going_down), 1 - wall_x, wall_x)
        tex_x = np.minimum((wall_x * TEX_SIZE).astype(np.int32), TEX_SIZE - 1)

        # Side shading: walls hit on an x-face (east/west) are a bit darker
        shade = np.where(east_west, config.side_shade, 1.0) if debug.flags["side_shading"] else np.ones(self.rays)
        # Fog: how much of the wall's own colour is left at this distance (1 = all of it)
        fog = helpers.fog_factor(d) if debug.flags["fog"] else np.ones(self.rays)

        # Light: how bright the map is just in front of the wall (half a patch away from it)
        gap = 0.5 / lighting.PATCHES
        light = self.light_map.at(np.where(east_west, hit_x - np.where(going_right, gap, -gap), hit_x),
                                  np.where(east_west, hit_y, hit_y - np.where(going_down, gap, -gap)))

        lamps_on = debug.flags["lighting"]
        tint = lighting.light_color(light * fog, lamps_on) * shade[:, None]
        rgb = self.wall_pixels[texture, tex_x] * tint[:, None, :] + lighting.fog_color(fog, lamps_on)[:, None, :]
        return helpers.pack_colors(rgb, self.screen).ravel()

    # At a corner, draws a black vertical line down the slice;
    # otherwise draws black strips along the top and bottom of the slice (as borders)
    # screen: the screen's pixels as an array [y, x]
    def draw_edge_lines(self, screen, side, tile_x, tile_y, top, bottom, visible):
        # It is a corner if this ray hit a different face than the previous one:
        # either the wall orientation changed, or it is the same orientation but a
        # different wall line (e.g. a wall closer/further away)
        # Also a corner where a door meets a wall: the door is set back half a tile
        is_door = self.caster.tiles_at(tile_x, tile_y) == helpers.DOOR
        line = np.where(side == 0, tile_x, tile_y)  # vertical walls lie along x = tile_x, horizontal along y = tile_y
        corner = np.zeros(self.rays, dtype=bool)
        corner[1:] = (np.diff(side) != 0) | (np.diff(line) != 0) | (is_door[1:] != is_door[:-1])

        for i in np.flatnonzero(corner & visible):
            screen[top[i]:bottom[i] + 1, self.slice_x[i]] = 0

        columns = np.flatnonzero((visible & ~corner)[self.column_ray])
        rays = self.column_ray[columns]
        screen[top[rays], columns] = 0          # top strip
        screen[bottom[rays], columns] = 0       # bottom strip

    # Draws every sprite as a flat image facing the camera ("billboard"), furthest first,
    # skipping the slices where a wall is closer than the sprite
    def draw_sprites(self):
        if not self.sprites:
            return
        cos_a, sin_a = math.cos(self.angle), math.sin(self.angle)

        # Sprite positions relative to the camera:
        # depth = how far in front, lateral = how far to the right (y goes down the map)
        dx = np.array([s[0] for s in self.sprites]) - self.x
        dy = np.array([s[1] for s in self.sprites]) - self.y
        depth = dx * cos_a - dy * sin_a
        lateral = dx * sin_a + dy * cos_a
        dist = np.hypot(dx, dy)

        # Furthest first, so nearer sprites are drawn over farther ones
        for i in np.argsort(-dist):
            if depth[i] >= 0.05:    # not behind the camera (or right on top of it)
                # Size like a wall 1 tile away at this distance (with the fisheye correction off,
                # use the straight-line distance, like the walls do then)
                size = helpers.WALL_SCALE / (depth[i] if debug.flags["fisheye_fix"] else dist[i])
                # Same projection as the walls: centre of the screen + sideways offset scaled by distance
                screen_x = config.width / 2 + lateral[i] / depth[i] * helpers.WALL_SCALE
                x, y, name = self.sprites[i]
                light = 1.0 if name == "lamp" else self.light_map.at(x, y)      # lamps glow by themselves
                self.draw_sprite(name, depth[i], size, screen_x - size / 2, light)

    # Draws one sprite, size pixels wide and tall, with its left edge at screen column left
    # light: how brightly lit it is, 0 to 1
    def draw_sprite(self, name, depth, size, left, light):
        if name not in self.sprite_pixels:
            return
        rgb, alpha = self.sprite_pixels[name]

        # The texture column each slice shows, for slices whose centres fall inside the sprite
        # and where no wall is in front of it
        centres = (np.arange(self.rays) + 0.5) * config.width / self.rays
        tex_x = np.floor((centres - left) / size * TEX_SIZE).astype(np.int32)
        shown = (tex_x >= 0) & (tex_x < TEX_SIZE) & (depth < self.zbuffer)
        columns = np.flatnonzero(shown[self.column_ray])    # the screen columns of those slices
        if len(columns) == 0:
            return

        # The rows it covers, cut off at the edges of the screen
        sprite_top = self.wall_top(size)
        y0 = max(0, math.floor(sprite_top))
        y1 = min(config.height, math.floor(sprite_top) + int(size))
        if y1 <= y0:
            return
        tex_y = ((np.arange(y0, y1) + 0.5 - sprite_top) / size * TEX_SIZE).astype(np.int32)
        tex_y = np.clip(tex_y, 0, TEX_SIZE - 1)

        # Build the visible part as its own see-through image, then let pygame blend it in.
        # Columns hidden behind a wall in the middle of the sprite stay fully transparent.
        x0, x1 = columns[0], columns[-1] + 1
        image = pygame.Surface((int(x1 - x0), y1 - y0), pygame.SRCALPHA, 32)
        fog = helpers.fog_factor(depth) if debug.flags["fog"] else 1.0
        lamps_on = debug.flags["lighting"]
        rgb = rgb * lighting.light_color(light * fog, lamps_on) + lighting.fog_color(fog, lamps_on)
        colors = helpers.pack_colors(rgb, image, alpha).T   # now [y, x]
        rays = self.column_ray[x0:x1]
        pixels = colors[tex_y].take(np.clip(tex_x[rays], 0, TEX_SIZE - 1), axis=1)
        pixels[:, ~shown[rays]] = 0
        pygame.surfarray.pixels2d(image).T[:] = pixels
        self.screen.blit(image, (int(x0), y0))

    # Draws the 3D view (walls, then sprites over them)
    def draw(self):
        self.draw_walls()
        self.draw_sprites()

    def update(self, dt, mouse_dx=0, mouse_dy=0):
        self.move(dt, mouse_dx, mouse_dy)
        self.draw()
