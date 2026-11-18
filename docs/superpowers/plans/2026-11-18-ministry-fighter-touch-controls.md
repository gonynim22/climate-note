# 정부대전 체험판 휴대폰 조작 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 체험판(아티팩트) 페이지에 터치 화면에서만 보이는 레버·단추 넷·멈춤 단추를 붙여 휴대폰으로 할 수 있게 한다.

**Architecture:** 바꾸는 파일은 `output/design/ministry-fighter-20261113/web/template.html` 하나(+ 아티팩트 안내 글을 바꾸는 `build_artifact.py`). 입력은 키보드와 같은 길(`down[동작]` 집합 → `call("key_down"/"key_up")`)로 넣고, 레버 방향·단추 판정은 순수 함수로 떼어 브라우저에서 단언으로 확인한다. 게임 규칙·앱은 바꾸지 않는다.

**Tech Stack:** 순수 HTML·CSS·JS(외부 라이브러리 없음), Pointer Events, CSS 방향 조건(`orientation`), Pyodide 0.27.7(그대로).

**Spec:** `docs/superpowers/specs/2026-11-18-ministry-fighter-touch-controls-design.md`

## Global Constraints

- 앱(Qt 창)·`ministry_fighter/*.py`·키 배치(방향키, A·S·Z·X, Esc·Enter)는 바꾸지 않는다.
- `output/`은 저장소가 추적하지 않는다: 템플릿 변경은 커밋되지 않는다. 커밋은 문서(작업 기록)만 한다.
- `build_artifact.py`의 `swap()` 기준 글(예: `"  canvas { display:block;"`, `<p class="sub">…`, `OLD_LOADER`, `OLD_IMAGE`)은 템플릿에 정확히 한 번씩 남아야 한다(없으면 묶기가 멈춘다).
- 아티팩트 페이지 16MB 이하, 외부 스크립트는 Pyodide 그대로(새로 넣지 않는다).
- 동작 이름: `up·down·left·right·main_light·main_heavy·sub_light·sub_heavy·menu`. 단추: 윗줄 `sub_light`(몸 약)·`sub_heavy`(몸 강), 아랫줄 `main_light`(장비 약, 메뉴 확인)·`main_heavy`(장비 강, 메뉴 뒤로).
- 레버 중립 반경 25%, 8칸(45°), 머무름 4°. 단추 사이 판정 18%(같은 줄 약·강만 둘 다). 진동 12ms. 터치 판단 `(pointer: coarse)` 또는 (`maxTouchPoints > 0` 그리고 `(hover: none)`), 주소 해시에 `touch`가 있으면 강제로 켠다.

## Review Focus

- 키보드와 터치로 같은 동작을 함께 누르면 한 번 누름이고, 하나를 떼도 다른 쪽이 누르고 있으면 계속 눌려 있다 → 과제 1 단언 `hold/letGo`.
- 레버를 칸 경계(22.5°) 근처에서 흔들어도 방향이 깜빡이지 않는다 → 과제 1 단언(머무름).
- 손가락이 단추 판 밖으로 미끄러져도 가장 가까운 단추가 눌린 채이고, 손을 떼면 모두 놓인다 → 과제 1 단언(판 밖 좌표) + 과제 3 손 시험.
- 페이지가 가려지거나(앱 전환·알림) 터치가 취소되면 눌린 것이 모두 놓인다(겨루는 중이면 지금처럼 멈춤) → 과제 1 `releaseAll` 단언 + 과제 3.
- PC(마우스) 화면은 조작판이 보이지 않고 지금과 같다 → 과제 2·3에서 `#touch` 없이 데스크톱 크기로 확인.

---

### Task 1: 터치 입력의 뼈대(순수 판정 함수 + 누름 공유)

**Files:**
- Modify: `output/design/ministry-fighter-20261113/web/template.html` (키 처리 `document.addEventListener("keydown"…)`·`keyup`·`blur` 부분과 그 앞에 함수 추가)

**Interfaces:**
- Produces:
  - `leverDirection(dx: number, dy: number, radius: number, previous: number) -> number` — 숫자패드 방향(5 중립, 1~9). dy는 화면 아래가 +.
  - `DIRECTION_ACTIONS: {[digit]: string[]}` — 8:["up"], 2:["down"], 4:["left"], 6:["right"], 7:["up","left"], 9:["up","right"], 1:["down","left"], 3:["down","right"], 5:[].
  - `padButtons(x: number, y: number, w: number, h: number) -> string[]` — 단추 판(2×2) 안 좌표의 눌린 동작들. 판 밖 좌표는 판 안으로 끌어와 판정.
  - `hold(action: string, source: string) -> void`, `letGo(action: string, source: string) -> void` — 집합이 비었다가 차면 `key_down`, 비면 `key_up`. 키보드 source는 `e.code`, 터치는 `"touch:" + 이름`.
  - `releaseAll() -> void` — 모든 집합을 비우고(키 뗌은 부르지 않음) 터치 상태도 지운다. blur·visibilitychange(hidden)에서 부른 뒤 지금처럼 `lose_focus`.

- [ ] **Step 1: 확인 단언을 먼저 적어 둔다(브라우저에서 돌릴 것)**

```js
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
console.assert(leverDirection(0, 0, 50, 5) === 5);
console.assert(leverDirection(10, 0, 50, 5) === 5);          // 반경 25%(12.5) 안은 중립
console.assert(leverDirection(40, 0, 50, 5) === 6 && leverDirection(0, -40, 50, 5) === 8);
console.assert(leverDirection(-30, 30, 50, 5) === 1 && leverDirection(30, 30, 50, 5) === 3);
const a25 = (deg) => [40 * Math.cos(deg * Math.PI / 180), -40 * Math.sin(deg * Math.PI / 180)];
console.assert(leverDirection(...a25(25), 50, 6) === 6);       // 경계 22.5° + 머무름 4° 안: 앞 방향 유지
console.assert(leverDirection(...a25(25), 50, 5) === 9);
console.assert(leverDirection(...a25(27), 50, 6) === 9);
console.assert(eq(padButtons(10, 10, 200, 200), ["sub_light"]) && eq(padButtons(190, 190, 200, 200), ["main_heavy"]));
console.assert(eq(padButtons(100, 20, 200, 200), ["sub_light", "sub_heavy"]));     // 같은 줄 사이: 둘 다
console.assert(eq(padButtons(20, 100, 200, 200), ["main_light"]));             // 가운데 줄은 아랫줄(위아래 동시는 없음)
console.assert(eq(padButtons(-30, 10, 200, 200), ["sub_light"]));                // 판 밖은 끌어와 판정
```

`hold/letGo` 단언: `call`을 잠시 감싸 `key_down`·`key_up` 부른 수를 센다 — `hold("sub_light","KeyA")`, `hold("sub_light","touch:pad1")` 뒤 key_down 1번, `letGo(…,"KeyA")` 뒤 key_up 0번, `letGo(…,"touch:pad1")` 뒤 key_up 1번. `releaseAll()` 뒤 모든 `down[동작].size === 0`.

- [ ] **Step 2: 함수 없이 페이지를 열어 단언이 실패(ReferenceError)하는지 본다**

Run: 로컬 서버(launch `ministry-fighter-web`)로 `artifact/local.html#touch`를 열고 javascript_tool로 Step 1을 돌린다.
Expected: `leverDirection is not defined`.

- [ ] **Step 3: 함수를 넣고 키보드 처리가 `hold/letGo/releaseAll`을 쓰게 바꾼다**

`leverDirection`: `|(dx,dy)| < 0.25·radius`면 5. 각도 `θ = atan2(-dy, dx)`(도). `previous`가 5가 아니고 θ와 그 방향 중심각의 차가 `22.5 + 4` 이하면 `previous`. 아니면 `round(θ/45) mod 8` → [6,9,8,7,4,1,2,3]. `padButtons`: x·y를 [0,w)·[0,h)로 끌어오고 줄 = y < h/2 ? 윗줄 : 아랫줄, `|x − w/2| < 0.18·(w/2)`면 그 줄 둘 다, 아니면 왼쪽/오른쪽 하나. `keydown`은 `e.repeat`이면 무시하고 `hold(action, e.code)`, `keyup`은 `letGo(action, e.code)`, `blur`·`visibilitychange`(hidden)은 `releaseAll()` 뒤 `refresh(call("lose_focus")); draw();`. `down` 집합은 KEYS 값 + `menu`를 모두 담는다(지금 그대로).

- [ ] **Step 4: 단언이 모두 통과하고 키보드로 메뉴·연습 대전이 지금처럼 되는지 본다**

Run: `build_artifact.py pyodide-0.27.7` → 로컬 사본 맞추기 → `local.html#touch` 새로 고침 → Step 1 단언(콘솔 오류 0), 이어 키보드로 제목→연습→한 판(`↓↘→ + Z`가 특수기로 인식되는지 파란 줄 확인).
Expected: `console.assert` 실패 0, 파란 줄에 특수기 이름.

### Task 2: 조작판 화면(세로·가로, 터치에서만)과 손가락 연결

**Files:**
- Modify: `output/design/ministry-fighter-20261113/web/template.html` (`<div id="game">` 안 조작판 마크업, `<style>`, `fit()`, 시작 부분)
- Modify: `output/design/ministry-fighter-20261113/web/build_artifact.py` (안내 글 swap 문구)

**Interfaces:**
- Consumes: Task 1의 `leverDirection`, `DIRECTION_ACTIONS`, `padButtons`, `hold`, `letGo`, `releaseAll`.
- Produces: `touchMode() -> boolean`(터치 판단 + `#touch`), `<body>`의 `touch` 클래스(조작판·짧은 안내를 보이고 키보드 안내를 숨김). 요소 id: `controls`, `lever`, `knob`, `pad`(안에 단추 넷 `data-action`), `pause`.

- [ ] **Step 1: 확인 항목을 먼저 적는다(브라우저 크기 바꿔 가며 볼 것)**

- 데스크톱 크기, `#touch` 없음: `#controls`가 `display:none`, 키보드 안내가 보인다.
- 세로 390×844 + `#touch`: 게임 화면이 폭에 맞고(가로 넘침 없음, `document.documentElement.scrollWidth <= 390`), 그 아래 왼쪽 레버·오른쪽 2×2 단추·멈춤 단추, 짧은 손가락 안내 한 줄.
- 가로 844×390 + `#touch`: 게임 화면이 높이에 맞아 세로 넘침이 없고(`scrollHeight <= 390`), 레버 왼쪽·단추 오른쪽.
- 단추 글: 큰 `약`/`강`, 작은 `몸`/`장비`, Z·X에 `확인`/`뒤로`. 단추 넷 각각 56px 이상.

- [ ] **Step 2: 지금 페이지를 세로 크기로 열어 위 항목이 실패하는지 본다**

Run: resize_window 390×844, `local.html#touch`.
Expected: 조작판이 없다(실패).

- [ ] **Step 3: 마크업·CSS·연결을 넣는다**

- 조작판: 레버(원형 받침 + 손잡이, 8방향 불빛은 받침 테두리 조각 8개 중 하나 켬), 단추 판(2×2 붙은 판, 줄마다 다른 색), 작은 멈춤(⏸) 단추. `touch-action:none; user-select:none; -webkit-touch-callout:none`, `contextmenu` 막기. `touch`일 때 캔버스도 `touch-action:none`(두 번 눌러 확대 막기).
- 레버: `pointerdown`에서 `setPointerCapture`, 받침 중심 기준 `leverDirection`(반경 = 받침 반지름) → `DIRECTION_ACTIONS` 차이만 `hold/letGo`(source `"touch:lever"`), 손잡이는 엄지를 따라가되 반지름 안으로. `pointerup/pointercancel/lostpointercapture`에서 방향 5.
- 단추 판: 손가락(pointerId)마다 눌린 동작 목록을 두고 `pointerdown/move`에서 `padButtons(판 기준 좌표)`와의 차이만 `hold/letGo`(source `"touch:pad" + pointerId`), 새로 눌린 동작이 있으면 `navigator.vibrate?.(12)`. 떼면 그 손가락 것 모두 `letGo`.
- 멈춤: 누르면 `hold("menu","touch:pause")`, 떼면 `letGo`.
- 화면 방향: CSS `@media (orientation: portrait)`는 세로 쌓기(게임 → 조작판), `(orientation: landscape)`는 가로 3단(레버 | 게임 | 단추). `fit()`은 `touch`일 때 세로는 폭 기준, 가로는 (창 높이 − 여백) 기준으로 캔버스 표시 크기를 정한다(캔버스 내부 배율은 지금처럼 정수 2~5, 표시 크기는 CSS). `resize`·`orientationchange`에서 `fit()`.
- `touch`일 때 `.help`(키보드 안내) 숨기고 짧은 안내: `레버로 움직이고 고릅니다 · 약/강 단추로 공격 · 아래 약=확인, 강=뒤로 · 같은 줄 약·강 사이를 누르면 강화판 · ⏸ 멈춤`.
- `build_artifact.py`: `.sub` 바꿈 문구를 `PC는 키보드로, 휴대폰은 화면 아래 레버·단추로 할 수 있습니다. 진행은 저장되지 않습니다(새로 열면 처음부터). 등장 부처와 이야기는 모두 꾸며 낸 패러디입니다.`로.

- [ ] **Step 4: Step 1 항목을 세 크기로 확인하고 사진을 남긴다**

Run: `build_artifact.py` → 로컬 사본 맞추기 → 세 크기(데스크톱, 390×844, 844×390)로 `local.html`(`#touch` 유무) 열어 Step 1 항목 확인, 세로·가로 사진 저장(`output/design/ministry-fighter-touch-20261118/`).
Expected: 항목 모두 맞음, 콘솔 오류 0.

### Task 3: 손가락 흉내로 끝까지 해 보기, 아티팩트 올리기, 기록

**Files:**
- Modify: `docs/work/2026-11-13-ministry-fighter.md`(새 절 '체험판 손질 셋 — 메뉴 새 그림·기획처 일러스트·휴대폰 조작'과 '검증 증거'·'미해결과 인계')
- 아티팩트 https://claude.ai/artifact/HHk9hpZL8wfRM6jdG3y2CP (같은 주소 갱신)

**Interfaces:**
- Consumes: Task 2의 요소 id와 동작.

- [ ] **Step 1: 세로 크기에서 합성 PointerEvent로 끝까지 해 본다**

Run: 390×844 `local.html#touch`에서 javascript_tool로 `pointerdown/move/up`(pointerType `"touch"`)을 레버·단추에 보낸다: 오프닝 건너뛰기(화면 누름) → 레버 ↓ + 아래 약으로 '연습' 고르기 → 캐릭터 확정 → 연습 대전에서 레버 ↓→↘→→ + 아래 약 → 파란 줄 특수기 이름, 윗줄 약·강 사이 누름 → 두 동작 모두 눌림(`down.sub_light`·`down.sub_heavy` 크기 1), 손가락을 판 밖으로 끌기 → 가까운 단추 유지, 떼기 → 모두 0, `visibilitychange` 흉내 → 멈춤 화면.
Expected: 각 단계 상태(`state.mode`, 파란 줄)가 맞다.

- [ ] **Step 2: 데스크톱 크기에서 키보드로 지금과 같은지 다시 본다(조작판 없음)**

- [ ] **Step 3: 아티팩트를 같은 주소로 다시 올린다**

아티팩트를 먼저 읽고(read), 같은 `url`에 페이지(`artifact/ministry-fighter.html`)와 바뀐 파일(`game/ministry_fighter/data/2026/art/budget.png`, `…/sprites_hd/menu/portraits.png`)만 `files`로 올린다(나머지는 그대로 남는다).

- [ ] **Step 4: 작업 기록·메모를 쓰고 기록만 커밋한다**

```bash
git add docs/work/2026-11-13-ministry-fighter.md
git commit -m "docs: 정부대전 체험판 손질 셋(메뉴 새 그림·기획처 일러스트·휴대폰 조작) 기록"
```
