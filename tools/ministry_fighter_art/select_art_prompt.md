<!--
「정부대전」 캐릭터 선택 화면 일러스트 Codex 요청서 틀(개발 자료, 배포물에 넣지 않는다). 선택 화면 설계 7절.
2026-11-15 사용자 결정으로 다시 썼다: "자세·표정·눈매가 너무 똑같다, 인게임과 같을 필요 없고 복장은 비슷하되 자세·아우라가
독창적이어야", 비율은 약 3.5등신, 여성 캐릭터는 다리 벌린 자세·엉덩이·몸 곡선 강조 금지(공공기관용).
{ID}·{NAME}·{AURA}·{OUTFIT}·{POSE}·{FACE}·{EFFECT}를 캐릭터마다 채운다. 옷·장비는 겉모습 파일
tools/ministry_fighter_art/looks/<id>.py 첫머리를 영어로 옮기고, 아우라·자세·표정은 이미 있는 캐릭터와 겹치지 않게 새로 정한다
(실루엣과 눈만 봐도 누군지 알게). 결과를 output/design/ministry-fighter-chars/<id>/codex_prompt.md로 쓰고 같은 폴더에
  set_reference_<x>.png  : 대표 일러스트(tools/ministry_fighter_art/reference/<x>.png, README 규칙) 가운데 자세가 서로 다른 셋~넷
  current_<id>.png       : (있으면) 지금 대전 도트 세 장(서기·서서 X·이김)을 보간 없이 키운 그림
를 두고(대표 일러스트가 이미 있는 캐릭터를 다시 그릴 때는 그 그림을 old_select_<id>.png로 붙이고 옷·색·장비·안경류·성별·나이는
그대로 둔다. 대표 일러스트를 바꾸는 것은 사용자 승인 뒤에만)
  codex exec -s workspace-write -C <그 폴더> --skip-git-repo-check -i <그 폴더>/set_reference_….png …(셋~넷) [-i <그 폴더>/current_<id>.png] -o <그 폴더>/codex_last.txt - < codex_prompt.md
로 만든다. Codex 설정은 ~/.codex/config.toml의 gpt-6.1-sol·medium(사용자 결정 2026-11-15).
2026-11-15부터 순서는 일러스트 먼저 → 사용자 승인 → 그 옷·색·실루엣으로 대전 도트 겉모습이다(README '스무 명' 표가 기준).
결과 select_<id>.png는 직접 보고 확인한다: 같은 사람·옷, 3.5등신 안팎, 다른 캐릭터와 다른 자세·표정, 단정함, 글자·표식 없음,
몸 전체와 발바닥. 그다음 tools/dev_ministry_fighter_art_card.py로 정리한다(머리 꼭대기 줄은 머리카락·모자까지, 들어 올린
장비·효과는 빼고, 발바닥 줄은 가장 낮은 신발 바닥 윤곽).
이 주석 줄은 요청서에 넣지 않는다.
-->
Use your image generation tool to create exactly ONE image (do not draw it with code, do not make variations).

This is the character-select illustration of one fighter in an original 2D fighting game ("정부대전 2026", Korean government ministries as fighters, every fighter is an ordinary civil-servant employee). The game is made for public-sector workplaces, so the picture must be modest and respectful.

## The set

The attached `set_reference_*.png` are approved illustrations of other fighters. Each has its OWN pose, face, eyes and aura, at about 3.5 heads tall, so the roster reads like a great fighting-game cast where every character is recognisable from the silhouette and the eyes alone. Draw this fighter as the next member of that set:
- Match their proportions (about 3.5 heads tall, adjusted for this fighter's build below) and rendering technique (polished detailed modern pixel art, bold dark outline, cel shading with strong highlights).
- Do NOT copy their poses, faces or expressions. This fighter's pose, face and aura must be clearly different from all of them.

Other attachments (when present):
- `current_{ID}.png`: the in-game pixel sprite of this fighter. Use it for the outfit, colors, hair and gear. The pose and face do NOT need to match it.
- `old_select_{ID}.png`: this fighter's approved representative illustration. Keep exactly its outfit, colors, hair, gear, eyewear, gender and age.

## Fighter: the "{NAME}"

Aura: {AURA}

Outfit and gear:
{OUTFIT}
- An ID badge on a lanyard with NO text or logo on it.

Pose:
{POSE}

Face:
{FACE}

Effect:
{EFFECT}

## Rules for every effect

Every effect must be a solid, opaque, crisp pixel shape with a dark outline. NO soft glow, no blur, no translucent haze, no gradient aura (the background will be removed automatically, so soft effects break).

## Image

- One full-body character. The WHOLE body must be inside the image: from the top of the head (and any raised gear or effect) to the soles of the shoes, with a clear margin on every side. The standing foot (or both feet) rests on one ground line with the sole visible. Do not crop anything.
- Modest and respectful: no emphasis on chest, hips or backside, no suggestive pose; women never stand with legs spread wide.
- Crisp pixel art (no blur, no painterly brush strokes).
- Plain flat light grey background (#e6e9ee), nothing else in the scene, no shadow on the ground other than a small soft ellipse under the feet.
- About 1024 x 1024 pixels.

## Must not appear

No text, letters, numbers, logos, government emblems, flags, military rank or unit insignia, real people's likeness, weapons other than the gear named above, and do not imitate any existing game character.

## When finished

Copy the generated image into the current directory as `select_{ID}.png`, then reply with its file name and pixel size. Do not create or change any other files.
