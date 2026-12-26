# Debug toggles and on-screen info
#
# Number keys 0-9 switch effects on and off, so you can see what each one does.
# The FPS counter is always shown in the top-right; H shows or hides the list of toggles.

import pygame
import config
import helpers

# Each effect: (key, name shown on screen), all on by default
_TOGGLES = {
    "textures":     (pygame.K_1, "Textures"),
    "side_shading": (pygame.K_2, "Side shading"),
    "edge_lines":   (pygame.K_3, "Edge lines"),
    "fisheye_fix":  (pygame.K_4, "Fisheye correction"),
    "fog":          (pygame.K_5, "Fog"),
    "minimap":      (pygame.K_6, "Minimap"),
    "head_bob":     (pygame.K_7, "Head bob"),
    "sound":        (pygame.K_8, "Sound"),
    "crosshair":    (pygame.K_9, "Crosshair"),
    "lighting":     (pygame.K_0, "Lighting"),
}

# Current state of every toggle, read by the rest of the game, e.g. debug.flags["fog"]
flags = {name: True for name in _TOGGLES}
show_help = False

_font = None
_fps_surf = None
_fps_timer = 0.0
_help_surf = None   # remade only when a toggle changes


# Call for every KEYDOWN event. Returns True if the key was a debug key.
def handle_key(key):
    global show_help, _help_surf, _fps_surf
    if key == pygame.K_h:
        show_help = not show_help
        _fps_surf = None    # redraw the FPS line now, since its "(h: debug keys)" hint changes
        return True
    for name, (toggle_key, _) in _TOGGLES.items():
        if key == toggle_key:
            flags[name] = not flags[name]
            _help_surf = None
            return True
    return False


# Builds the help list: one line per toggle, plus how to hide it
def _make_help_surf():
    lines = [f"{pygame.key.name(key)}  {label}: {'ON' if flags[name] else 'OFF'}"
             for name, (key, label) in _TOGGLES.items()]
    lines.append("h  hide this list")
    rendered = [helpers.make_outlined_text(line, _font) for line in lines]
    surf = pygame.Surface((max(r.get_width() for r in rendered),
                           sum(r.get_height() for r in rendered)), pygame.SRCALPHA)
    y = 0
    for r in rendered:
        surf.blit(r, (0, y))
        y += r.get_height()
    return surf


# Draws the FPS counter (always) and the toggle list (when H was pressed) in the top-right
def draw(screen, clock, dt):
    global _font, _fps_surf, _fps_timer, _help_surf
    if _font is None:
        _font = pygame.font.SysFont(None, 24)

    # Only update the FPS number 4 times a second, so it's readable instead of flickering
    _fps_timer -= dt
    if _fps_surf is None or _fps_timer <= 0:
        _fps_timer = 0.25
        hint = "" if show_help else "  (h: debug keys)"
        fps = clock.get_fps()   # 0 for the first few frames, until pygame has measured some
        fps_text = f"{fps:.0f}" if fps > 0 else "--"
        _fps_surf = helpers.make_outlined_text(f"FPS: {fps_text}{hint}", _font)

    margin = 8
    screen.blit(_fps_surf, (config.width - _fps_surf.get_width() - margin, margin))

    if show_help:
        if _help_surf is None:
            _help_surf = _make_help_surf()
        screen.blit(_help_surf, (config.width - _help_surf.get_width() - margin,
                                 margin + _fps_surf.get_height() + 4))
