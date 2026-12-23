This is a rendering project which uses ray casting to render a 3d scene.
Uses Pygame for rendering.

Controls:
- WASD - movement
- mouse or left and right arrow keys - move camera
- Esc - free the mouse cursor (click in the window to lock it again)
- 1-6 - turn effects on/off: textures, side shading, edge lines, fisheye correction, fog, minimap
- H - show/hide the list of debug keys
- left shift - sprint

Run Instructions:
- Download dependencies using "pip install -r requirements.txt"
- Run command "python main.py"

Demo

*Video is a bit outdated but it still gives the general idea*

https://github.com/user-attachments/assets/9c9240f4-0688-46b5-b3ac-589f0445ee83


What is Ray Casting?

Ray Casting is a graphics technique that shoots rays (you can see the visualization on the minimap shown by green lines) from a point (the camera position) to render a 3d interface. The interface is rendered using many slices of vertical rectangles. The main idea is, the longer a ray takes to travel until it hits a wall, the shorter the ray's rectangle is on the screen. This is because objects farther away will be seen smaller. The Ceiling and Floor are just visual tricks made by fading rectangles into the fog as they go into the distance (center of the screen). If you want to see a more low-level visualization of the rays/rectangles, go into config.py and reduce the number of rays and you will be able to see each individual slice of rectangle more clearly. (Right now, the ray count is 600).


Features
- Player Collision with walls
- Wall Distance Fading
- Wall Edge Highlights
- Minimap
- Floor and Ceiling
- Mouse Look
- Side Shading (east/west walls are darker, set by side_shade in config.py)
- Wall Textures
- Fog (colour and thickness set by fog_color and fog_density in config.py)
- Minimap coloured by wall texture
- FPS counter and debug keys to turn each effect on and off
- Sprites: barrels ("B" in the map) that hide behind walls and block movement


Wall Textures

Each wall in the map in config.py is a digit from 1 to 9, which says which texture it uses: 1 = brick, 2 = stone, 3 = wood. Each wall type uses the image assets/wall_<digit>.png. The first time you run the game, the default textures are drawn in code and saved there. To use your own art, replace one of those PNGs, or add a new one (e.g. assets/wall_4.png) and use that digit in the map. Images are scaled to 64x64. Wall types with no image are drawn in plain grey.


Sprites

A "B" in the map places a barrel in the middle of that tile. Sprites are flat images that always turn to face the camera ("billboards"), which works well for round objects like barrels. The image is assets/sprite_barrel.png (made in code on first run, like the wall textures): it stands for a whole tile from floor to ceiling, so draw the object at the bottom with a transparent background. While drawing the walls, the distance to the wall in every slice is saved (a "depth buffer"); each sprite is then drawn slice by slice, furthest sprite first, skipping slices where a wall is closer, so sprites hide correctly behind walls.
