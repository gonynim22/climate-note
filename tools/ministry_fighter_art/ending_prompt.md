# 엔딩 그림 요청서 틀 (엔딩 설계 6.2, 대표 그림 README 규칙 1~8)

`{…}` 자리를 채워 그림마다 `output/design/ministry-fighter-ending/<이름>/codex_prompt.md`로 쓴다. 기준 그림은 같은
폴더에 사본을 두고 `codex exec … -i <그림>`으로 붙인다. 견본 `night`(승인 2026-11-16)의 요청서가 이 틀의 원본이다.

---

Use your image generation tool to create exactly ONE image (do not draw it with code, do not make variations).

This is one scene from the ending of an original 2D pixel-art fighting game, "정부대전 2026": twenty fighters, one for each Korean government ministry, at a friendly annual martial-arts festival between ministries. The game is made for public-sector workplaces, so the picture must be modest, warm and respectful.

The ending is quiet and lyrical. {이 장면의 글: 영어로 옮긴 대사·이야기 글, 무엇을 느끼게 하는 장면인가}

## The scene

{장면: 장소·시간·날씨, 누가 어디서 무엇을 하는가(주장 그림은 주장이 왼쪽, 협업 상대가 오른쪽, 두 사람 같은 크기), 앞·뒤 배경}

- Keep the BOTTOM 25 percent calm and simple, because one line of text will be placed there later. {spring만: Keep the TOP 35 percent sky and cherry blossoms only, because the credits will scroll there.}

## The fighters

Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.

{등장인물마다 한 줄: 부처(영어), 나이·성별, 머리, 옷과 색, 장비, 안경·안대·선글라스 같은 눈 장식. 성평등부는 정령(README 표)}

- Hands: {손이 보이는 사람마다: 어느 손이 그림의 어느 쪽에 있고 무엇을 쥐었는지, 엄지가 어느 쪽인지}. Each hand has five fingers drawn clearly; no extra or merged fingers.

## Mood and style

- {분위기: 노을·겨울밤·봄 햇살처럼 빛과 색으로 만드는 서정. 꽉 찬 그림이라 창 불빛·노을·햇살 같은 부드러운 빛은 괜찮다}
- Match the polish of quality_reference.png (detailed, carefully shaded modern pixel art, bold dark outlines, cel shading), but not its content.
- Crisp pixel art (no painterly brush strokes, no heavy blur).

## Rules

- Modest and respectful: no emphasis on chest, hips or backside, no suggestive pose.
- No text, letters or numbers anywhere, no logos, government emblems, flags with patterns, Taegeuk or Mugunghwa or Korean-peninsula patterns, no real uniform or insignia, no real people's likeness, no blood, no weapons other than each fighter's own gear, and do not imitate any existing game or game characters.
- Do not copy the labels of the reference pictures into the picture.

## Image

- The picture fills the whole frame edge to edge.
- Aspect ratio 16:9, about 1672 pixels wide.

## When finished

Copy the generated image into the current directory as `{이름}.png`, then reply with its file name and pixel size. Do not create or change any other files.
