Use your image generation tool (built-in image_gen) to create exactly ONE image (do not draw it with code, do not make variations).

Image 1 `canon.png` is the approved reference illustration of this fighter. Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.
Image 2 `idle.png` is the APPROVED in-game idle sprite and image 3 `walk.png` an approved walking frame of the same fighter: same pixel style, same body proportions (about 3.5 heads tall), same colors. One logical pixel = {K} x {K} image pixels in images 2 to 4.
Image 4 `guide.png` is the idle sprite with red outlines in front of it: {GUIDE}

## Move
This is the special move "{TITLE}": {SUMMARY}

## Sheet
A 1536 x 1024 landscape true-alpha PNG in exactly FOUR COLUMNS by TWO ROWS, eight evenly spaced invisible cells. Each sprite stays entirely inside its own cell with broad transparent margins on every side; a stretched leg, arm or gear must still end well before the cell edge, never touching the neighbouring cell. Same body scale in every cell as cell 1. Facing screen RIGHT in three-quarter view, like image 2, unless a pose says otherwise.

POSES IN EXACT CELL ORDER, top row left to right, then bottom row left to right:
1. idle_reference: exactly the idle of image 2.
{POSES}

{FEET}

## Identity and hands
- {HANDS}
- Each hand attached to its own arm, one thumb and four fingers (grips simplified). Palm seen: thumb toward the body. Back of hand seen: thumb outward.
- {DECORUM}

## Style
Same pixel-art style as image 2: chunky uniform pixel blocks, flat 2-3 tones per material, at most 48 colors, dark one-pixel outline. {EFFECT} No glow, blur, translucency, antialiasing, gradients, dithering, cast shadow, ground, scenery, writing, digits, logos, government symbols, opponent or extra objects. Blank badge if present.

## When finished
Save the image as `generated/special.png` (RGBA PNG, 1536 x 1024, fully transparent background), then reply with its file name and pixel size. Do not create or change any other files.
