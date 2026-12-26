This is a rendering project which uses ray casting to render a 3d scene.
Uses Pygame for rendering.

Controls:
- WASD - movement
- mouse or arrow keys - move camera (left/right and up/down)
- Esc - free the mouse cursor (click in the window to lock it again)
- 0-9 - turn effects on/off: textures, side shading, edge lines, fisheye correction, fog, minimap, head bob, sound, crosshair, lighting
- H - show/hide the list of debug keys
- left shift - sprint
- space - jump
- left ctrl (hold) - crouch (slower, and no sprinting)
- E - open/close the door in front of you

Run Instructions:
- Download dependencies using "pip install -r requirements.txt"
- Run command "python main.py"

Demo

*Video is a bit outdated but it still gives the general idea*

https://github.com/user-attachments/assets/9c9240f4-0688-46b5-b3ac-589f0445ee83


What is Ray Casting?

Ray Casting is a graphics technique that shoots rays (you can see the visualization on the minimap shown by green lines) from a point (the camera position) to render a 3d interface. The interface is rendered using many slices of vertical rectangles. The main idea is, the longer a ray takes to travel until it hits a wall, the shorter the ray's rectangle is on the screen. This is because objects farther away will be seen smaller. The Ceiling and Floor are textured using "floor casting" (see below); with textures turned off (key 1) they are just visual tricks made by fading rectangles into the fog as they go into the distance (center of the screen). If you want to see a more low-level visualization of the rays/rectangles, go into config.py and reduce the number of rays and you will be able to see each individual slice of rectangle more clearly. (Right now, the ray count is 600).


Features
- Player Collision with walls
- Wall Distance Fading
- Wall Edge Highlights
- Minimap
- Floor and Ceiling
- Mouse Look, including up and down (limit set by max_look in config.py)
- Side Shading (east/west walls are darker, set by side_shade in config.py)
- Wall Textures
- Textured floor and ceiling (floor casting with numpy)
- Fog (colour and thickness set by fog_color and fog_density in config.py)
- Minimap coloured by wall texture
- FPS counter and debug keys to turn each effect on and off
- Lamps ("L" in the map) that light up the area around them and cast shadows
- Sprites: barrels ("B" in the map) that hide behind walls and block movement
- Sliding doors ("D" in the map) that close by themselves
- Jumping and crouching (heights and gravity in config.py)
- Crosshair (crosshair_size in config.py)
- Ray casting and drawing done with numpy
- Head bob while walking (head_bob in config.py)
- Sounds: footsteps, doors (quieter further away, and from the left or right), bumping into walls, background hum


Ray Casting with Numpy

The usual way to cast a ray is to step it through the map tile by tile until it reaches a wall, but a Python loop doing that for 600 rays every frame is slow. Walls only ever lie along the grid lines of the map, so raycast.py instead works out where every ray crosses every grid line, ignores the crossings that don't lead into a wall, and keeps the closest one. That is more arithmetic, but numpy does it on whole arrays at once, so it is much faster. The walls, sprites, floor and ceiling are drawn the same way: numpy works out which texture pixel each screen pixel shows, all in one go. Things there is only one of, like the player's movement, are still plain Python, because numpy is slower for single numbers.


Jumping and Crouching

Both change the height of the camera (player.eye, from 0 = floor to 1 = ceiling). The horizon is always level with the camera, so from higher up more of each wall is below the horizon and less is above it; the floor also looks further away and the ceiling closer. It is only visual: the map is flat, so you can't jump over barrels or crouch under anything.


Lamps and Lighting

An "L" in the map hangs a lamp from the ceiling of that tile (you can walk under it). When the game starts, lighting.py splits every tile into 16x16 patches and casts a ray from each nearby lamp to each patch, to see whether a wall is in the way. The result is a light map: how bright every spot of the map is, including shadows. While playing, lighting something is just a lookup: once per pixel for the floor and ceiling, once per ray for the walls, and once per sprite.

Light and fog are combined as texture x (light x fog factor) + fog colour x (1 - fog factor), where the fog factor is how much of a thing's own colour still gets through at that distance. The first part only needs one brightness number per pixel, so copies of the floor textures at 64 brightness levels are prepared in advance.

Limits: the light map never changes, so doors block light as if they were always closed, and each wall slice is evenly lit from top to bottom. The brightness, reach and colour of the lamps, and how dark the unlit areas are, can be set in config.py.


Wall Textures

Each wall in the map in config.py is a digit from 1 to 9, which says which texture it uses: 1 = brick, 2 = stone, 3 = wood. Each wall type uses the image assets/wall_<digit>.png. The first time you run the game, the default textures are drawn in code and saved there. To use your own art, replace one of those PNGs, or add a new one (e.g. assets/wall_4.png) and use that digit in the map. Images are scaled to 64x64. Wall types with no image are drawn in plain grey.


Looking Up and Down

Looking up or down slides the whole picture down or up by moving the horizon, instead of really tilting the camera. This trick is called "y-shearing" and was used in games like Duke Nukem 3D. Walls stay perfectly vertical, so each ray still draws one vertical slice and nothing about the ray casting changes. The downside is that the picture gets more stretched the further you look up or down, because a real camera would tilt instead of slide.

max_look in config.py sets how far the horizon can move, in pixels. The default of 400 is about 21 degrees at the default screen size and field of view. Higher values let you look further, but the stretching becomes more noticeable, and by about 600 (30 degrees) you mostly see only floor or ceiling unless you are near a wall. Looking straight up or down is not possible with this method, however high max_look is, because it would need an infinite shift.


Sprites

A "B" in the map places a barrel in the middle of that tile. Sprites are flat images that always turn to face the camera ("billboards"), which works well for round objects like barrels. The image is assets/sprite_barrel.png (made in code on first run, like the wall textures): it stands for a whole tile from floor to ceiling, so draw the object at the bottom with a transparent background. While drawing the walls, the distance to the wall in every slice is saved (a "depth buffer"); each sprite is then drawn slice by slice, furthest sprite first, skipping slices where a wall is closer, so sprites hide correctly behind walls.


Doors

A "D" in the map is a door; it needs walls on both sides of it. The door is a flat panel through the middle of its tile, so it looks set into the wall. When you look at a door within reach, "(E) Open Door" appears; press E to open it: it slides sideways into the wall next to it, and closes by itself 3 seconds after opening (but never while you are standing in the doorway). Only the closed part of the door is solid, so you can walk right up to it, and slip through as soon as the gap is wide enough. For each ray, the game checks where it crosses the middle line of the door's tile: if that point is on the part of the door that has already slid away, the ray carries on through the doorway, otherwise it hits the door. The part of the door that has slid into the wall is never drawn, since you can't see inside a wall. The textures are assets/door.png and assets/door_frame.png (the sides of the doorway).


Sounds

The sounds are assets/step_1.wav, step_2.wav, bump.wav, door.wav and ambient.wav. Like the textures, they are made in code the first time the game runs (from sine waves and filtered noise), so you can replace any of them with your own .wav file. Volumes are sound_volume and ambient_volume in config.py. Footsteps are timed with the head bob: a step plays each time the view dips. If the computer has no audio device, the game runs without sound.


Floor and Ceiling Textures

The floor is flat, so no extra rays are needed: a pixel r rows below the horizon always sees the floor at the same distance (WALL_SCALE x camera height / r tiles), and its column gives the direction. Player position + distance x direction is the spot on the floor that pixel sees, and the fractional part of that spot picks the texture pixel (one texture per map tile). The ceiling works the same way, using the camera's distance below it. Because this is one calculation per pixel instead of per column, it is done with numpy on the whole screen at once, at half resolution, and the brightness levels are prepared in advance as darker copies of the textures. The textures are assets/floor.png and assets/ceiling.png (64x64, or any power of two).
