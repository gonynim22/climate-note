<!--
「정부대전」 무대 그림 Codex 요청서 틀(개발 자료, 배포물에 넣지 않는다). 무대 설계 6절.
{SCENE}·{LAYERS}·{EXTRA_BANS}를 무대마다 채워 output/design/ministry-fighter-arenas/<id>/codex_prompt.md로 쓰고,
  codex exec -s workspace-write -C <그 폴더> --skip-git-repo-check -i <그 폴더>/quality_reference.png -i <그 폴더>/reference_game.png -o <그 폴더>/codex_last.txt - < codex_prompt.md
로 만든다. 결과는 tools/dev_ministry_fighter_arena.py로 정리한다. 이 주석 줄은 요청서에 넣지 않는다.
quality_reference.png는 사용자가 만든 청사 앞마당 그림(v2, 품질 기준, 2026-11-15 사용자 "처음 임시 배경 정도의 퀄리티")이다.
-->
You are making background art for a small 2D pixel-art fighting game ("정부대전 2026").
Use your image generation tool to create the images (do not draw them with code).

Two images are attached:
- `quality_reference.png` is the QUALITY TARGET. Match its level of detail and polish: rich, carefully shaded modern pixel art with soft lighting, depth haze on far objects, textured foliage clusters, paving/ground texture, small props, clouds with highlights and shadows. Do not copy its content or composition; only its quality, density of detail and painterly pixel-art style.
- `reference_game.png` is the current game screen at 3x (fighters, HUD, old placeholder background). Use it for the color mood and for the scale of the fighters standing in the scene.

## The stage

{SCENE}

## Size and layout (important)

- Each image: a wide image about 2000 x 790 pixels (about 2.5:1), the same size and framing as `quality_reference.png`.
- Detailed pixel art like the quality reference. The game shows it at about one sixth of this size, so keep pixel clusters crisp and readable rather than noisy.
- Side view, like a classic 2D fighting game stage, seen from the front. The fighters' feet stand on a line at 82.5% of the height from the top. The ground the fighters stand on is visible from about 75% of the height down to the bottom edge, and it continues across the whole width.
- The fighters are about 30% of the image height tall and have dark outlines and saturated colors. Keep enough contrast in the middle band (from about 30% to 82% of the height) that they stay readable, but do not empty it: background detail there is welcome, as in the quality reference.

## Colors

- Bright, pleasant daytime colors in harmony with both attached images. No neon.
- Navy and gold are used by the HUD; do not use large navy or gold areas in the background.
- Never use pure magenta #FF00FF or vivid magenta/purple anywhere in the art (that color is reserved as the cut-out key below). Soft pinks such as cherry blossoms are fine.

## Must not appear

No text, letters, signs with writing, logos, flags, flagpoles, national symbols, emblems, seals, statues, people, animals, vehicles, weapons, or recognizable real landmarks.{EXTRA_BANS}

## Files to save in the current directory (exact names)

1. `full.png` — the complete scene.
{LAYERS}

Make every layer by editing `full.png` (use it as the reference image) so that shapes, positions, colors and the same level of detail line up exactly when the layers are stacked back together. Keep each layer as detailed as `full.png`; do not simplify the layers. In every layer except the first, every pixel that does not belong to that layer is pure #FF00FF. Where a layer would show a hole because something in front covered it in `full.png`, extend that layer's content naturally into the hole. A layer marked "drifting" scrolls sideways forever: keep its shapes away from the left and right 10% of the image so it can wrap around without a visible seam.

## When finished

Copy the generated files into the current directory with the exact names above, then reply with a short list: file name and pixel size for each. Do not create or change any other files. Do not install anything.
