# Sliding doors
#
# A "D" in the map is a door tile between two walls. The door is a flat panel through the
# middle of the tile. When it opens it slides sideways into the wall next to it: the part
# that has slid away is just not drawn (it's inside a solid wall, so you could never see it).
# E opens/closes the door in front of you; an open door closes by itself after a few seconds.

import math
import pygame
import helpers
import sound

OPEN_TIME = 0.75        # seconds to slide fully open (or closed)
STAY_OPEN = 3.0         # seconds a door stays open before closing by itself
REACH = 1.5             # how far away (in tiles) the player can open a door from


class Door:
    def __init__(self, x, y, horizontal):
        self.x = x                      # tile position
        self.y = y
        self.horizontal = horizontal    # True: panel runs along x (walls to the left and right)
        self.open = 0.0                 # 0 = closed, 1 = fully open
        self.opening = False            # moving towards open (True) or closed (False)
        self.timer = 0.0                # time left before closing by itself

    # True if a square of half-width r at (x, y) overlaps the panel when it is `amount` open.
    # The panel is a thin line through the middle of the tile, covering positions amount..1 along it
    # (the rest has slid into the wall).
    def blocks(self, x, y, r, amount, margin=0.0):
        if self.horizontal:
            across = y - (self.y + 0.5)     # distance from the panel's line
            lo, hi = x - r - self.x, x + r - self.x
        else:
            across = x - (self.x + 0.5)
            lo, hi = y - r - self.y, y + r - self.y
        return abs(across) < r + margin and hi > amount and lo < 1

    # True if the player is standing in the doorway: where the panel would be when closed
    def player_in_doorway(self, player):
        return self.blocks(player.x, player.y, player.radius, 0.0, margin=0.05)

    def update(self, dt, player):
        if self.opening:
            self.open = min(1.0, self.open + dt / OPEN_TIME)
            if self.open >= 1.0:
                self.timer -= dt
                if self.timer <= 0 and not self.player_in_doorway(player):
                    self.opening = False
                    self.play_sound(player)
        else:
            if self.open > 0 and self.player_in_doorway(player):
                # Never close on the player: open again instead
                self.opening = True
                self.timer = STAY_OPEN
                self.play_sound(player)
            else:
                self.open = max(0.0, self.open - dt / OPEN_TIME)

    # True if pressing E would do something: open it, or close it (not while you're in the doorway)
    def can_toggle(self, player):
        return not (self.opening and self.player_in_doorway(player))

    # Called when the player presses E while facing this door
    def toggle(self, player):
        if not self.can_toggle(player):
            return
        if self.opening:
            self.opening = False      # close early
        else:
            self.opening = True
            self.timer = STAY_OPEN
        self.play_sound(player)

    # Sliding sound, coming from the door's position
    def play_sound(self, player):
        sound.play_at("door", self.x + 0.5, self.y + 0.5, player)


# Finds every door in the map. Returns {(tile x, tile y): Door}
# The door faces whichever way has walls on both sides of it
def find_doors(map):
    doors = {}
    for ri, row in enumerate(map):
        for ci, val in enumerate(row):
            if val == helpers.DOOR:
                walls_left_right = (helpers.wall_type(ci - 1, ri, map) not in (0, helpers.DOOR) and
                                    helpers.wall_type(ci + 1, ri, map) not in (0, helpers.DOOR))
                doors[(ci, ri)] = Door(ci, ri, horizontal=walls_left_right)
    return doors


def update(doors, dt, player):
    for door in doors.values():
        door.update(dt, player)


# Returns the door the player is looking at, if its panel is straight ahead within reach,
# otherwise None. (The panel counts even where it has slid open, so an open door can be closed.)
def facing_door(doors, player):
    dx, dy = math.cos(player.angle), -math.sin(player.angle)
    checked = set()
    steps = 30
    for i in range(steps + 1):
        t = REACH * i / steps
        px, py = player.x + dx * t, player.y + dy * t
        tile = (int(px), int(py))
        if tile in doors:
            if tile in checked:
                continue
            checked.add(tile)
            door = doors[tile]
            # Where the line of sight crosses the door's middle line
            if door.horizontal:
                if dy == 0: continue
                cross = (door.y + 0.5 - player.y) / dy
                along = player.x + dx * cross - door.x
            else:
                if dx == 0: continue
                cross = (door.x + 0.5 - player.x) / dx
                along = player.y + dy * cross - door.y
            if 0 < cross <= REACH and 0 <= along <= 1:
                return door
        elif helpers.is_wall(px, py, player.map):
            return None     # a wall is in the way
    return None


# Opens or closes the door the player is looking at (E key). Returns True if there was one.
def interact(doors, player):
    door = facing_door(doors, player)
    if door:
        door.toggle(player)
    return door is not None


# Shows "(E) Open Door" / "(E) Close Door" below the centre of the screen when facing a door
_font = None
_prompts = {}

def draw_prompt(screen, doors, player):
    global _font
    door = facing_door(doors, player)
    if door is None or not door.can_toggle(player):
        return
    text = "(E) Close Door" if door.opening else "(E) Open Door"
    if text not in _prompts:
        if _font is None:
            _font = pygame.font.SysFont(None, 32)
        _prompts[text] = helpers.make_outlined_text(text, _font)
    surf = _prompts[text]
    screen.blit(surf, (screen.get_width() / 2 - surf.get_width() / 2, screen.get_height() / 2 + 60))
