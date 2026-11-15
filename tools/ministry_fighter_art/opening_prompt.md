# 오프닝 그림 요청서 틀 (Codex 이미지 생성)

오프닝 설계 6.2의 그림 열넷을 Codex로 그릴 때 쓴다. 그림마다 메인 작업 폴더 `output/design/ministry-fighter-opening/<이름>/`에
아래 '공통' 앞부분 + 그 그림의 절 + '공통' 뒷부분을 이어 `codex_prompt.md`로 두고, 붙일 그림을 그 폴더에 복사한 뒤 실행한다.

    codex exec -s workspace-write -C <그 폴더> --skip-git-repo-check -i <붙일 그림>... -o <그 폴더>/codex_last.txt - < codex_prompt.md

- 등장 캐릭터마다 `tools/ministry_fighter_art/reference/<id>.png`를 `ref_<id>.png`로 붙인다(대표 일러스트 README 규칙 1). 보스 그림자(bosses)에는 붙이지 않는다(알아볼 수 없게).
- 장면 그림(hall·eyes_climate·eyes_defense·clash)에만 무대 품질 기준 그림(`output/design/ministry-fighter-arenas-v2/sejong/quality_reference.png`)을 `quality_reference.png`로 붙인다. 로고·효과·보스 그림자에 붙이면 배경 장면을 그려 넣을 수 있어 붙이지 않고, 그 요청서에서는 품질 기준 줄을 뺀다(등장 캐릭터가 없으면 기준 그림 줄도 뺀다).
- 결과는 `<이름>.png`로 그 폴더에 저장된다. 정리 도구 `tools/dev_ministry_fighter_opening_art.py prepare`가 게임 자료로 바꾼다.
- 설정은 gpt-6.1-sol·medium(사용자 2026-11-15). 한 장에 5시간 한도의 약 1.3~2%.

## 공통 앞부분

```
Use your image generation tool to create exactly ONE image (do not draw it with code, do not make variations).

This picture is part of the 30-second opening of an original 2D pixel-art fighting game, "정부대전 2026": every fighter is an ordinary civil-servant employee of a Korean government ministry, and the game is a friendly annual martial-arts festival between ministries. The game is made for public-sector workplaces, so everything must be modest, friendly and respectful. Hits are comic (stars, dust, wind), never violent.
```

## 그림마다의 절

- **logo_title** (오려 냄, 약 3.4:1): `The game's title logo: the four Korean syllables 정부대전 written exactly like this, in this order, nothing else. Bold, blocky, slightly slanted arcade fighting-game lettering, metallic gold-to-orange vertical gradient, a thick dark navy outline, a short dark 3D extrusion below-right, a thin bright highlight along the top edges. Original lettering: do not imitate any existing game logo. Double-check every syllable: 정 부 대 전.`
- **logo_year** (오려 냄, 약 2.6:1): `The year mark under the title logo: the four digits 2026 only. Bold metallic gold digits with a thick dark navy outline and a thin bright highlight, matching an arcade fighting-game title.`
- **hall** (꽉 참, 약 2:1): `A wide establishing shot of the festival venue on the morning of the tournament: a broad open plaza in front of a modern, generic low-rise government office complex (not any real building), plain colored banners and pennants WITHOUT any pattern or writing, white event tents, a low barrier with a crowd of small spectator silhouettes, soft early-morning sunlight and a pale blue sky with a few clouds. No fighters, no close-up people.`
- **eyes_climate** (꽉 참, 약 5.6:1 가로 띠): `An extreme close-up band across the eyes of the fighter in ref_climate.png: from just above the yellow headband to just below the eyes, filling the whole width. Bright, determined eyes with a confident glint, brown hair strands, a hint of the green sprout above. Keep her exactly as in the reference.`
- **eyes_defense** (꽉 참, 약 5.6:1 가로 띠): `An extreme close-up band across the eyes of the fighter in ref_defense.png: from her hairline to just below the eyes, filling the whole width. Sharp, steady, unsmiling eyes, short dark-brown hair and her hairpin. Keep her exactly as in the reference.`
- **clash** (꽉 참, 16:9): `The two fighters of ref_climate.png and ref_defense.png meet in mid-air at the centre: waist-up framing, climate from the left swinging her pinwheel staff, defense from the right striking with an open knife-hand; the staff and the hand meet in the middle with a big comic impact burst (white core, yellow rays, a few stars). Dramatic diagonal speed lines in the background, no scenery. Keep both fighters exactly as in the references; no blood, no wounds, no pain.`
- **bosses** (오려 냄, 16:9): `Two towering, mysterious shadow figures standing side by side, seen from the front, completely solid black silhouettes with a thin dark outline: you must NOT be able to tell who they are (no face, no clothes, no hair details). The left figure is an old man, slightly shorter and broad; the right figure is a middle-aged woman, the tallest, standing perfectly straight. Only their eyes glow: two small crisp GOLD eye shapes on the left figure, two small crisp RED eye shapes on the right figure. One tiny crisp gold glint near the left figure's hand and one tiny crisp red glint near the right figure's hand.`
- **burst** (오려 냄, 1:1): `A single comic impact burst: a spiky star with 10 to 14 sharp uneven points, a white core, a yellow middle and an orange rim, a thick dark outline, a few tiny crisp star sparks around it.`
- **speed** (오려 냄, 16:9): `A bundle of horizontal speed lines streaming from left to right: long tapering white streaks of different lengths with a light-blue edge, denser in the middle band, crisp ends.`
- **wind** (오려 냄, 1:1): `A swirling wind ring: two or three crisp curved teal-and-white gust bands spiralling around an empty centre, with four or five small green leaves caught in it.`
- **spirit** (오려 냄, 1:1): `A rising fighting-spirit aura: angular, crisp olive-green and white energy flames shooting upward from the bottom edge, like a hard-edged pixel fire, empty in the centre.`
- **versus** (오려 냄, 약 1.6:1): `The two letters VS, bold and slanted, red with a gold metallic border and a thick dark outline, a small crisp spark at one corner.`
- **ink** (오려 냄, 약 4.2:1): `One broad horizontal stroke of red ink made with a big calligraphy brush, crossing the whole width: crisp edges, a few dry-brush splits at the ends, a couple of small ink drops. No writing.`
- **group** (꽉 참, 16:9, 2026-11-15 사용자 "마지막 모든 캐릭터가 보이는 곳은 Codex로 1장, 지금은 따로따로 느낌"): 스무 명이 한 장면에 어울린 단체 그림. 요청서는 이 틀의 공통 앞부분 대신 전용 요청서(메인 작업 폴더 `output/design/ministry-fighter-opening/group-a/codex_prompt.md`: 스무 명 특징 목록, 세 줄 엇갈림·모두 비슷한 크기·가운데 주인공 없음, 위 35%는 로고 자리로 비움)를 쓰고 글자 없는 모음 그림(`roster_reference.png`)·대회장(`venue_reference.png`)·품질 기준을 붙인다.
- **sparkle** (오려 냄, 1:1): `Five or six crisp four-pointed sparkles of different sizes, white with a pale-gold edge, loosely scattered.`

## 공통 뒷부분

```
## Rules

- Keep each fighter exactly as in the attached reference illustration: same outfit, colors, hair, gear, eyewear, gender and age.
- Match the polish and detail of the attached quality_reference.png (detailed, carefully shaded modern pixel art), but not its content.
- Modest and respectful: no emphasis on chest, hips or backside, no suggestive pose; women never stand with legs spread wide and never bend so that the hips stick out.
- No text, letters or numbers (except the exact title characters asked for above), no logos, government emblems, flags, Taegeuk or Mugunghwa or Korean-peninsula patterns, no real uniform or insignia, no real people's likeness, no blood or wounds, no weapons other than the fighters' own gear, and do not imitate any existing game or game logo.

## Image

{FORM}

## When finished

Copy the generated image into the current directory as `{NAME}.png`, then reply with its file name and pixel size. Do not create or change any other files.
```

`{FORM}`은 오려 내는 그림이면:

```
- Pure flat #FF00FF magenta background everywhere outside the subject (it will be removed automatically). Do not use magenta or pink inside the subject.
- Every shape is crisp and opaque with a dark outline: NO soft glow, no blur, no translucent haze, no gradient aura (soft edges break when the background is removed).
- The whole subject fits inside the image with a clear margin; nothing is cropped.
- Aspect ratio about {RATIO}, about {WIDTH} pixels wide.
```

꽉 찬 그림이면:

```
- The picture fills the whole frame edge to edge (no border, no blank background).
- Crisp pixel art (no painterly brush strokes, no heavy blur).
- Aspect ratio about {RATIO}, about {WIDTH} pixels wide.
```
