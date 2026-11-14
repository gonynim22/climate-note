<!--
「정부대전」 무대 그림 Codex 요청서 틀(개발 자료, 배포물에 넣지 않는다). 무대 설계 6절.
{SCENE}·{LAYERS}·{EXTRA_BANS}를 무대마다 채워 output/design/ministry-fighter-arenas/<id>/codex_prompt.md로 쓰고,
  codex exec -s workspace-write -C <그 폴더> --skip-git-repo-check -i <그 폴더>/reference_game.png -o <그 폴더>/codex_last.txt - < codex_prompt.md
로 만든다. 결과는 tools/dev_ministry_fighter_arena.py로 정리한다. 이 주석 줄은 요청서에 넣지 않는다.
-->
You are making background art for a small 2D pixel-art fighting game ("정부대전 2026").
Use your image generation tool to create the images (do not draw them with code).
The attached screenshot `reference_game.png` is the current game screen at 3x: fighters, HUD and the old placeholder background. Match its color mood.

## The stage

{SCENE}

## Size and grid (important)

- Each image: 1920 x 756 pixels (2.54:1). If that size is impossible, use the closest wide size and keep the same layout proportions.
- Pixel art on a strict grid: every art pixel is a 6 x 6 block (the art is 320 x 126 "dots"). No anti-aliasing, no blur, no gradients finer than the grid, no dithering noise.
- Limited palette: about 48 colors in total for the whole scene.
- Side view, like a classic 2D fighting game stage. The fighters' feet stand on the line y = 624 (82.5% from the top). The floor is visible from about y = 570 down to the bottom.
- Between y = 260 and y = 624 (where the fighters' bodies are), keep the background calm and low in contrast: no big dark shapes, no busy details, no thick dark outlines. The fighters (dark outlines, saturated colors) must stand out clearly against it.

## Colors

- Harmonize with the screenshot: soft, slightly lighter and less saturated than the fighters. No neon.
- Navy and gold are used by the HUD; do not use large navy or gold areas in the background.
- Never use pure magenta #FF00FF or near-magenta pinks/purples anywhere in the art (that color is reserved as the cut-out key below).

## Must not appear

No text, letters, signs with writing, logos, flags, flagpoles, national symbols, emblems, seals, statues, people, animals, vehicles, weapons, or recognizable real landmarks.{EXTRA_BANS}

## Files to save in the current directory (exact names)

1. `full.png` — the complete scene.
{LAYERS}

Make every layer by editing `full.png` (use it as the reference image) so that shapes, positions and colors line up exactly when the layers are stacked back together. In every layer except the first, every pixel that does not belong to that layer is pure #FF00FF. Where a layer would show a hole because something in front covered it in `full.png`, extend that layer's content naturally into the hole. A layer marked "drifting" scrolls sideways forever: keep its shapes away from the left and right 10% of the image so it can wrap around without a visible seam.

## When finished

Copy the generated files into the current directory with the exact names above, then reply with a short list: file name and pixel size for each. Do not create or change any other files. Do not install anything.
