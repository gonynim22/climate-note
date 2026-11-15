<!--
「정부대전」 캐릭터 선택 화면 일러스트 Codex 요청서 틀(개발 자료, 배포물에 넣지 않는다). 선택 화면 설계 7절.
{NAME}·{DESCRIPTION}·{BUILD}·{GEAR}를 캐릭터마다 채워(설명은 겉모습 파일 tools/ministry_fighter_art/looks/<id>.py
첫머리를 영어로) output/design/ministry-fighter-chars/<id>/codex_prompt.md로 쓰고, 같은 폴더에
  current_<id>.png   : 지금 대전 도트 세 장(서기·서서 X·이김)을 보간 없이 키운 그림
  style_reference.png: output/design/ministry-fighter-chars/climate/climate_redesign.png(사용자가 승인한 기후부 일러스트)
  background_style.png: 무대 그림 한 장(품질 기준)
를 두고
  codex exec -s workspace-write -C <그 폴더> --skip-git-repo-check -i <그 폴더>/current_<id>.png -i <그 폴더>/style_reference.png -i <그 폴더>/background_style.png -o <그 폴더>/codex_last.txt - < codex_prompt.md
로 만든다. 결과 select_<id>.png는 tools/dev_ministry_fighter_art_card.py로 정리한다(머리 꼭대기·발바닥 줄·몸 가운데 열을 재서).
이 주석 줄은 요청서에 넣지 않는다.
-->
Use your image generation tool to create exactly ONE image (do not draw it with code, do not make variations).

This is the character-select illustration of one fighter in an original 2D fighting game ("정부대전 2026", Korean government ministries as fighters, every fighter is an ordinary civil-servant employee).

Attached:
- `current_{ID}.png`: the current in-game pixel sprite of THIS fighter (three poses, enlarged). Keep this person's identity exactly: the same hair, clothes, colors, accessories and weapon. Make the illustration recognisably the same person as this sprite.
- `style_reference.png`: the approved illustration of another fighter of the same game. Match its art style exactly so that all fighters look like one set: polished, detailed modern pixel art, bold dark outline, soft cel shading with strong highlights, compact proportions (about 2.5 heads tall), big readable eyes, confident fighting-game charm. Use the same kind of framing: one full-body character on a plain background.
- `background_style.png`: a stage of this game, for the overall quality level only.

## Fighter

The "{NAME}" fighter.
{DESCRIPTION}
- Build: {BUILD}
- An ID badge on a lanyard with NO text or logo on it.
- {GEAR}

## Image

- One full-body character, side view facing RIGHT, in a dynamic ready-to-fight stance, like `style_reference.png`.
- The WHOLE body must be inside the image: from the top of the head to the soles of both shoes, with a clear margin on every side. Both feet stand on the same ground line and the soles are visible. Do not crop anything.
- Crisp pixel art (no blur, no painterly brush strokes), rich but limited shading, strong highlights.
- Plain flat light grey background (#e6e9ee), nothing else in the scene, no shadow on the ground other than a small soft ellipse under the feet.
- About 1024 x 1024 pixels.

## Must not appear

No text, letters, numbers, logos, government emblems, flags, military rank or unit insignia, real people's likeness, weapons other than the ones named above, and do not imitate any existing game character.

## When finished

Copy the generated image into the current directory as `select_{ID}.png`, then reply with its file name and pixel size. Do not create or change any other files.
