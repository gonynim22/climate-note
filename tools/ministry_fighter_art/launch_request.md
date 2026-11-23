Use your image generation tool (built-in image_gen) to create exactly ONE image (do not draw it with code, do not make variations).

Image 1 `canon.png` is the approved reference illustration of this fighter. Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.
Image 2 `idle.png` is the APPROVED in-game idle sprite and image 3 `walk.png` an approved walking frame of the same fighter: same pixel style, same body proportions (about 3.5 heads tall), same colors. One logical pixel = {K} x {K} image pixels in images 2 to 4.
Image 4 `guide.png` is the idle sprite with a red rectangle in front of it: the area the strike must hit.

## Sheet
A 1536 x 1024 landscape true-alpha PNG in exactly THREE COLUMNS by TWO ROWS, six evenly spaced invisible cells. Each sprite stays entirely inside its own cell with broad transparent margins on every side, raised arms and gear included. Same body scale in every cell as cell 1. Facing screen RIGHT in three-quarter view, like image 2.

POSES IN EXACT CELL ORDER, top left to top right, then bottom left to bottom right:
1. idle_reference: exactly the idle of image 2.
2. launch_ready: {READY}
3. launch_strike: {STRIKE} The striking point (gear head, fist, palm or foot) is at or just above head height, inside the upper part of the red rectangle of image 4, moving upward. {EFFECT}
4. launch_high: {HIGH}
5. launch_recover: bringing the arms and gear back down, knees bending a little.
6. launch_settle: almost back to the idle of image 2, one moment before standing still.

{FEET} This is an upward strike from the ground that knocks the opponent into the air; it must not look like a jump.

## Identity and hands
- {HANDS}
- Each hand attached to its own arm, one thumb and four fingers (grips simplified). Palm seen: thumb toward the body. Back of hand seen: thumb outward.
- {DECORUM}

## Style
Same pixel-art style as image 2: chunky uniform pixel blocks, flat 2-3 tones per material, at most 48 colors, dark one-pixel outline. The only effect allowed is the one named in pose 3: a few short crisp outlined pixel streaks or pieces touching or very close to the gear, using colors already in image 2. No glow, blur, translucency, antialiasing, gradients, dithering, cast shadow, ground, scenery, writing, digits, logos, government symbols, opponent or extra objects. Blank badge if present.

## When finished
Save the image as `generated/launch.png` (RGBA PNG, 1536 x 1024, fully transparent background), then reply with its file name and pixel size. Do not create or change any other files.
