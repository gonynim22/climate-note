# 첫판 이야기 그림 요청서 틀 (4판 대회·첫판 이야기 설계 2026-11-26 6.6·7절, 대표 그림 README 규칙 1~8)

`{…}` 자리를 채워 주장마다 `output/design/ministry-fighter-prologue/<식별자>/codex_prompt.md`로 쓴다. 붙이는 그림은 같은
폴더에 사본을 두고 `codex exec -m gpt-6.2-sol -c model_reasoning_effort="medium" -s workspace-write -C <폴더> -i <그림>… < codex_prompt.md`로
붙인다: 주장 기준 그림 `reference/<id>.png`, 맞은편 창의 그림자용 `reference/budget.png`·`reference/finance.png`(기획처·재경부
주장이면 그 주장 것만), 품질 기준으로 같은 주장의 엔딩 그림 `data/2026/ending/captain_<id>.webp`를 PNG로 바꾼 사본
(`quality_reference.png`). 엔딩 요청서 틀(`ending_prompt.md`)과 같은 짜임이다.

---

Use your image generation tool to create exactly ONE image (do not draw it with code, do not make variations).

This is the opening story scene of an original 2D pixel-art fighting game, "정부대전 2026": twenty fighters, one for each Korean government ministry, at a friendly annual martial-arts festival between ministries. The game is made for public-sector workplaces, so everything must be warm, modest and respectful. It is the quiet night before the festival. The fighter is finishing their own work late on a winter night at the end of the year and is a little worried about two colleagues who have been working too hard and have become tense lately. {이 그림의 대사: 설계 6.6 표의 세 줄을 영어로 옮긴 것}

Each of the twenty fighters gets a picture with its OWN composition, camera angle, pose and gaze. Follow the composition below exactly; do not fall back to a generic "character on the left looking at a window on the right" layout.

## Composition (follow exactly)

(2026-11-26 사용자 '자세·구도·시선이 다 똑같다': 아래 다섯 줄을 주장마다 다르게 채운다. 설계 6.6 '다시 그린 구도' 표)

- Camera and framing: {카메라 거리·각도와 주장의 자리(왼쪽·가운데·오른쪽, 크게·작게)}
- Pose, action and gaze: {그 부처다운 자세와 시선(보는 이·위·뒤·옆얼굴·눈 감음)}
- The lit window: {기획처·재경부가 아닌 주장만: 불 켜진 창의 자리·크기·보이는 방식, 그리고 "inside it two small figures turning pages of documents late at night, seen only as small silhouettes (no faces visible); their body shapes and hair match budget_reference.png (a middle-aged woman with short permed hair and a vest) and finance_reference.png (an old man with a bald crown and white side hair)"}
- Light and color: {장면의 빛과 색}
- {기획처·재경부 주장만: The fighter's reflection in the dark night window looks a little unfamiliar: the same person, same outfit and hair, but with a colder, sharper look in the eyes. Do NOT show any transformed, monstrous or different-colored version of the character; only the expression in the reflection is different.}
- Keep the BOTTOM 25 percent calm and simple (floor, desk front or dark ground), because one line of text will be placed there later.

## The fighter

Keep the fighter exactly as in the first attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.

{주장 한 줄: 부처(영어), 나이·성별, 머리, 옷과 색, 장비, 안경·안대·선글라스 같은 눈 장식. 성평등부는 정령(README 표)}

- Hands: {손이 보이면: 어느 손이 그림의 어느 쪽에 있고 무엇을 쥐었는지, 엄지가 어느 쪽인지}. Each hand has five fingers drawn clearly; no extra or merged fingers.
- About 3.5 heads tall, the same proportions as the reference.

## Mood and style

- Quiet, lyrical winter night: warm desk or window light inside, cool blue night outside, a little snow is fine. Soft light from lamps and windows is fine because this is a full-frame picture.
- Match the polish and brightness of quality_reference.png (detailed, carefully shaded modern pixel art, bold dark outlines, cel shading), but not its content.
- Crisp pixel art (no painterly brush strokes, no heavy blur).

## Rules

- Modest and respectful: no emphasis on chest, hips or backside, no suggestive pose, no wide-legged stance for women.
- No text, letters or numbers anywhere (documents, screens and signs show only blank lines or shapes), no logos, government emblems, flags with patterns, Taegeuk or Mugunghwa or Korean-peninsula patterns, no real uniform or insignia, no real people's likeness, no blood, no weapons other than the fighter's own gear.
- Do not copy the labels of the reference pictures into the picture.

## Image

- The picture fills the whole frame edge to edge.
- Aspect ratio 16:9, about 1672 pixels wide.

## When finished

Copy the generated image into the current directory as `{식별자}.png`, then reply with its file name and pixel size. Do not create or change any other files.

---

## 2컷 요청서(설계 6.7, 2026-11-27)

`output/design/ministry-fighter-prologue/<식별자>_2/codex_prompt.md`로 쓴다(스무 장 요청서가 그 폴더들에 있다). 위 틀과 다른 점만:

- 붙이는 그림은 기준 그림 사본 `<식별자>_reference.png`와 승인된 1컷 원본 `<식별자>_cut1.png` 둘이다(그림자 창·품질 기준은 붙이지 않는다).
- 첫 문단은 "This is the SECOND shot of the opening story scene … The attached <id>_cut1.png is the FIRST shot of this same scene. This second shot is the same place, the same moment, the same outfit and the same lighting, but a much closer camera …"로 시작하고, 대사는 둘째·셋째 줄만 적는다.
- 구도 네 줄(카메라·자세와 시선·빛·손)은 1컷과 다른 카메라로 주장마다 따로 정하고, 아래 25%는 조용하게 비워 둔다(그림이 가운데 기준으로 다가가므로 얼굴을 가장자리에 두지 않는다). 핵심 동작(소품·불꽃 등)은 아래 4분의 1 위에 둔다.
- 화풍은 "Match the drawing style, pixel density, outlines and colors of <id>_cut1.png exactly"로 1컷에 맞춘다.
- 끝나면 `{식별자}_2.png`로 복사하고, `tools/dev_ministry_fighter_prologue_art.py <원본> --name <식별자> --cut 2`로 자료를 만든다.
