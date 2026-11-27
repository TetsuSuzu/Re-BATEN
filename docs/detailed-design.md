# Battle Pencil Revival (Web Game) Detailed Design Document

- Version: v0.4 (aligned with the implementation of input requirements ① to ⑨)
- Updated: 2026-11-12
- Target: Kiroween 2026 entry
- Parent document: [Basic Design Document](basic-design.md)
- Implementation baseline: `backend/app/`, `frontend/`, `.github/workflows/deploy.yml` (as of 2026-11)

This document takes the content of the Basic Design Document down to the implementation level. Differences from the Basic Design are listed in "11. Known Issues and Differences from the Basic Design".

Note: In-game text (move names, character names, UI labels, log lines, and AI prompts) is in Japanese in the product and source code. This document translates them into English, and gives the original Japanese in quotes where it matters.

---

## 1. Repository Structure

```
Re-BATEN/
├─ backend/
│  ├─ app/
│  │  ├─ main.py        API (FastAPI). Routing and battle progression. Lambda handler `handler` (Mangum)
│  │  ├─ ai.py          Calls Bedrock (Claude), generation and modification, retry and fallback
│  │  ├─ image.py       Image generation with Bedrock (Stable Image Core, us-west-2). ImageGenerationError
│  │  ├─ pencil.py      Validation and correction of AI output (normalize_pencil), limit constants
│  │  ├─ engine.py      Battle engine (face effects, simultaneous application, win/lose judgment). No external dependencies
│  │  ├─ store.py       State storage. DynamoDB (when BATTOEN_TABLE is set) / memory (when not set)
│  │  ├─ presets.py     Built-in Batoen (default Batoen, 3 CPU pencils)
│  │  ├─ schemas.py     Data types (Face / Character / Pencil / BattleState) and game constants
│  │  └─ i18n.py        Message catalog for the back end (battle log, command `message`, HTTPException `detail`, normalize_pencil fallback values) per locale (`ja` / `en`)
│  └─ tests/            pytest (AI, API, engine, commands, image generation, bug-fix specs)
├─ frontend/
│  ├─ index.html        Structure of the screens (S-01 to S-05). Loads Three.js through an import map
│  ├─ app.js            Screen transitions, API calls, battle progression, 3D pencil (pencilView)
│  ├─ battle-plan.js    Turn plan (`BattlePlan.planTurn`) and the skill result popup calculations (display model, placement, duration)
│  ├─ session.js        Initial value and reset of the play state accumulated in one play session (`initialPlayState` / `resetPlayState`). Does not touch the DOM, network, or localStorage
│  ├─ i18n.js           UI message catalog for Japanese and English, locale resolution, interpolation
│  ├─ styles.css        Global styles (dark + neon), battle screen styles
│  ├─ tests/            vitest (jsdom, fast-check)
│  └─ package.json      For the front-end tests only. Not used to run the app
├─ .github/workflows/
│  ├─ deploy.yml        Test → Lambda deployment → Amplify deployment (push to main and manual run)
│  └─ aws-connect.yml   AWS connection check through OIDC
└─ docs/                Basic Design Document and Detailed Design Document
```

## 2. Runtime Environment and Settings

| Item | Value | Source of setting |
|---|---|---|
| Lambda function | `battoen-api` (Python 3.14, 512MB, timeout 60 seconds, handler `app.main.handler`) | Checked at deployment |
| API | HTTP API `battoen-api` (API Gateway) | `/api/*` is forwarded by an Amplify rewrite |
| Front end | Amplify app `battoen-web` (default domain `d1g221eeyqz2yx.amplifyapp.com`) | Repository variable `AMPLIFY_APP_ID` |
| State storage | DynamoDB table `battoen-state` | Lambda environment variable `BATTOEN_TABLE` |
| AI model | `jp.anthropic.claude-haiku-5-5` (inference profile) | Environment variable `BEDROCK_MODEL_ID` (has a default) |
| Image model | `stability.stable-image-core-v1:1` (Stable Image Core 1.0) | Lambda environment variable `IMAGE_MODEL_ID` (has a default) |
| Image region | us-west-2 (Oregon) | Lambda environment variable `IMAGE_BEDROCK_REGION` (default us-west-2). `AWS_REGION` is a reserved variable fixed to Tokyo, so a different name is used |
| Image generation permission | Inline policy `battoen-image-invoke` on execution role `battoen-api-role` (`bedrock:InvokeModel`, only for `arn:aws:bedrock:us-west-2::foundation-model/stability.stable-image-core-v1:1`) | IAM |
| Region | ap-northeast-1 | Environment variable `AWS_REGION` (default ap-northeast-1), `AWS_REGION` in the workflow |
| Authentication (CI) | Assumes IAM role `kiro-2026` through GitHub OIDC | Repository variable `AWS_ROLE_ARN` |

In local runs, `BATTOEN_TABLE` is not set, so state is held in memory (no connection to AWS). Tests also run under the same condition.

## 3. Constants (Game Balance)

| Constant | Value | Defined in |
|---|---|---|
| Initial HP | 100 | `pencil.MAX_HP` |
| Maximum number of modifications | 3 | `schemas.MAX_REVISE_COUNT` |
| Maximum number of turns | 20 | `schemas.MAX_TURNS` |
| Cap on next-attack boost (stacked) | 30 | `pencil.BOOST_STACK_CAP` |
| Cap on move power | attack 30 / heal 20 / boost 15 / miss 0 | `pencil.POWER_CAP` |
| Healing potion recovery | 30 (HP cap 100) | `main.execute_command` |
| Power stone boost | +20 (boost cap 30) | `main.execute_command` |
| Remaining pencil swaps | 1 | Default of `schemas.BattleState.player_items` |
| Initial items | Healing potion 2, power stone 1 | Default of `schemas.BattleState.player_items` |

## 4. Data Structures

### 4.1 Face

| Field | Type | Constraint |
|---|---|---|
| face | int | 1 to 6 |
| name | str | 1 to 20 characters (AI output is truncated to 20 characters) |
| type | enum | `attack` `heal` `miss` `boost` |
| power | int | 0 or more. Clipped by `POWER_CAP` (miss is always 0) |
| text | str | Up to 60 characters (AI output is truncated) |

### 4.2 Character / Pencil

- **Character**: `name` (1 to 20 characters), `description` (up to 120 characters)
- **Pencil**: `name` (1 to 30 characters), `character`, `hp` (fixed at 100), `faces` (6 elements, in order of face 1 to 6)

### 4.3 BattleState (Battle)

| Field | Type | Description |
|---|---|---|
| id | str | Battle ID (hex of a UUID) |
| player / cpu | Pencil | The player's pencil and the CPU's pencil (chosen at random from the built-in ones) |
| player_hp / cpu_hp | int | 0 to 100 |
| player_boost / cpu_boost | int | Boost amount added to the next attack |
| turn | int | Current turn number (starts at 1. +1 each time a turn ends) |
| log | list[str] | Action log (all entries are kept) |
| result | `win` `lose` `draw` `null` | null means the battle is in progress |
| player_items | dict[str,int] | Remaining counts of `heal_potion` `power_stone` `pencil_swap` |

## 5. Storage Design (DynamoDB)

Table `battoen-state` (partition key `pk`, string). The value is put in the `body` attribute as a JSON string.

| Key (pk) | Content of body | Created / updated |
|---|---|---|
| `pencil#<pencil_id>` | `{ "pencil": Pencil, "revise_count": int }` | On generation, on modification |
| `battle#<battle_id>` | The whole BattleState | On battle start, on roll, on command |

- Reads and writes are confined to the `Store` interface (`get` / `put`) in `store.py`.
- Generation, modification, and battle processing each follow the order "read → calculate → write". Concurrent execution against the same battle is not assumed (single-player assumption).
- Time to live (TTL) is disabled (see chapter 11).

## 6. API Specification

All use JSON. Errors are returned in the FastAPI format (`{"detail": "..."}`).

### 6.1 `POST /api/battle-pencils` (Generate)

- Request: `{ "theme": "school principal" }` (1 to 40 characters)
- Processing: `ai.generate_pencil(theme)` → save (`revise_count` = 0)
- Response (200): `{ "id", "pencil", "revise_count": 0, "max_revise_count": 3 }`
- On failure: AI failures (communication, JSON, validation) return `DEFAULT_PENCIL` (the Principal Pencil). It does not become an error.
- Input error: 422 (theme is empty or exceeds 40 characters)

### 6.2 `POST /api/battle-pencils/{id}/revise` (Modify)

- Request: `{ "instruction": "make it look stronger" }` (1 to 200 characters)
- Processing:
  1. If `revise_count >= 3`, return 409 ("Modification is allowed up to 3 times...")
  2. `ai.revise_pencil(current pencil, instruction)` → save
  3. Add 1 to `revise_count` and save (it is also incremented when the AI fails and the original pencil is returned)
- Response (200): `{ "id", "pencil", "revise_count", "max_revise_count" }`
- Errors: 404 (no such Batoen), 409 (count exceeded), 422 (invalid input)

### 6.3 `POST /api/battles` (Start a battle)

- Request: `{ "pencil_id": "..." }`
- Processing: Loads the player's pencil, and picks one CPU pencil at random from `CPU_PENCILS`. Creates and saves a `BattleState`.
- Response (200): The whole BattleState (4.3)
- Error: 404 (no such Batoen)

### 6.4 `POST /api/battles/{id}/roll` (Roll)

- Processing: `resolve_turn` (7.2 below) makes each side roll once and applies the results simultaneously. Saves.
- Response (200):

```json
{
  "player": { "face": 4, "name": "Whistle", "type": "attack", "damage": 20, "heal": 0, "boost": 0, "hp": 80 },
  "cpu":    { "face": 5, "name": "Tea Time", "type": "heal", "damage": 0, "heal": 10, "boost": 0, "hp": 90 },
  "turn": 2,
  "result": null,
  "log": ["Your face 4 \"Whistle\": 20 damage", "CPU's face 5 \"Tea Time\": recovers 10 HP"],
  "turn_limit_reached": false,
  "player_boost": 0,
  "cpu_boost": 0
}
```

- `turn` is the value after application (the turn number to play next).
- `log` is the latest 2 lines.
- Errors: 404 (no such battle), 409 (the battle has already ended)

### 6.5 `POST /api/battles/{id}/command` (Command)

- Request: `{ "command": "surrender" | "use_item" | "swap_pencil", "item_name": "heal_potion" | "power_stone" }` (`item_name` is used only for `use_item`)
- Response (200): `{ "message", "player_hp", "cpu_hp", "turn", "result", "log", "player_items", "player", "player_boost", "cpu_boost" }`

| command | Effect | Turn | Main errors |
|---|---|---|---|
| `surrender` | The player loses (`result = lose`) | Does not advance | 409 (already ended) |
| `use_item` | Healing potion: HP +30 (cap 100). Power stone: next attack +20 (cap 30). Then the CPU rolls once and acts | Advances (the CPU also acts) | 400 (no stock), 409 |
| `swap_pencil` | Swaps to another built-in pencil (the one with the same name as the player's current pencil is excluded). Decreases the remaining count by 1 | Does not advance | 400 (remaining count is 0, or no swap target), 409 |

- Errors: 404 (no such battle), 409 (already ended), 422 (`command` outside the enum)

### 6.6 `GET /api/battles/{id}`

- Gets the battle state (for redrawing). The response is the whole BattleState.
- Error: 404

### 6.7 `POST /api/battle-pencils/{id}/image` (Generate a character image)

- Request: no body
- Processing: Loads the stored Batoen and calls Bedrock in us-west-2 with `image.generate_image(pencil)`. The image is not stored.
- Response (200): `{ "id", "image": "data:image/jpeg;base64,..." }` (about 0.5MB)
- Errors: 404 (no such Batoen), 502 (image generation failed. This includes Bedrock errors, exclusion by the content filter, and permission or contract problems)
- Billing: $0.04 per success. Failed calls are expected not to be billed (not confirmed).

## 7. Game Logic Details

### 7.1 Face Effects (`engine.apply_face`)

`boost` is "the amount of boost for the next attack held by the side that rolled this face".

| type | damage | heal | Next boost (boost_after) |
|---|---|---|---|
| attack | power + boost | 0 | 0 (consumed) |
| heal | 0 | power | keeps boost |
| boost | 0 | 0 | min(boost + power, 30) |
| miss | 0 | 0 | keeps boost |

### 7.2 Resolving One Turn (`engine.resolve_turn`)

1. The player and the CPU each pick one of their own 6 faces by uniform random numbers.
2. Calculate each effect (7.1).
3. **Simultaneous application**: For both sides, calculate `hp = clamp(hp + own heal − opponent's attack, 0, 100)`. The order is: heal first, then take the opponent's attack.
4. Update boost and add 2 lines to the log.
5. Judge the win/lose (7.3) and add 1 to `turn`.

### 7.3 Win/Lose Judgment (`engine._judge`)

| Condition | Result |
|---|---|
| Both HP are 0 or less | draw |
| The player's HP is 0 or less | lose |
| The CPU's HP is 0 or less | win |
| `turn >= 20` (the turn at the time of judgment) | The side with more HP wins. Equal HP is a draw |
| Otherwise | Continue (null) |

### 7.4 Handling the Turn Limit

- To prevent battles that never end because both sides keep rolling heals, the battle is cut off at 20 turns.
- The cutoff is decided by comparing HP. The result screen shows the "number of turns" (`result-detail`).

## 8. AI Integration Details (`ai.py`)

### 8.1 Calling

- Uses `converse` of `bedrock-runtime`.
- The system prompt goes in `system`, and the user input (the theme, or "current Batoen JSON + instruction") goes in `messages`.
- `inferenceConfig` is only `maxTokens: 3000`. `temperature` is not specified (deprecated for this model).
- For the response, only the `text` blocks of `output.message.content` are concatenated (to exclude reasoning blocks).

### 8.2 Extracting and Validating the Output

1. From the response, read from the first `{` to the last `}` as JSON (`_extract_json`).
2. Validate and correct with `normalize_pencil` (chapter 9).
3. Exceptions (invalid JSON, missing faces, communication errors, etc.) are retried only once.
4. If both attempts fail, return the fallback.
   - Generation: `DEFAULT_PENCIL`
   - Modification: the pencil before modification

### 8.3 Prompts (Key Points)

- Generation: "From the theme, create a character and moves for 6 faces, and output only JSON." `attack` is 0 to 30, `heal` is 0 to 20, `boost` is 0 to 15, `miss` is 0, and faces 1 to 6 must all be included.
- Modification: "Modify the current JSON according to the instruction, and output the whole result after the change in the same format. The rules are the same as for generation."

### 8.4 Image Generation (`image.py`)

- Client: `boto3.client("bedrock-runtime", region_name=IMAGE_REGION)`. A client separate from the text one (Tokyo) is created and reused within the process.
- Call: `invoke_model`. The request body is as follows.
  - `prompt`: `build_prompt(pencil)`. `Illustration of a character for a 1990s Japanese battle pencil toy: <name>. <description>. colorful, cute, anime style, centered, plain background` (the Japanese name and description are embedded as they are)
  - `negative_prompt`: `text, letters, watermark, signature, blurry, low quality`
  - `aspect_ratio`: `1:1`
  - `output_format`: `jpeg`
- Judging the result: If `finish_reasons` has a value, or `images` is empty, it is regarded as excluded by the content filter or similar, and `ImageGenerationError` is raised. Communication and permission errors are also folded into the same exception.
- The API layer (`main.py`) converts `ImageGenerationError` into 502.
- No retry (to keep billing and error display clear).

## 9. Validation and Correction of Output (`pencil.normalize_pencil`)

| Item | Rule |
|---|---|
| faces | If not an array, ValueError. Only elements with a face number of 1 to 6 are adopted, and if not all of 1 to 6 are present, ValueError (goes to retry) |
| type | Anything other than `attack` `heal` `boost` `miss` is corrected to `miss` |
| power | Converted to an integer (0 on failure). Below 0 becomes 0, and above `POWER_CAP` becomes the cap. miss is always 0 |
| name (move) | A string, truncated to 20 characters. If empty, "Move {number}" (Japanese: "技{番号}") |
| text | Truncated to 60 characters |
| character.name | Truncated to 20 characters. If empty, the pencil name, and if that is also missing, "Nameless" (Japanese: "名無し") |
| character.description | Truncated to 120 characters |
| pencil.name | Truncated to 30 characters. If empty, the character name + "Pencil" (Japanese: "ペンシル") |
| hp | Always 100 |

## 10. Error Handling and Behavior in Exceptional Cases

| Situation | Behavior | How it appears to the user |
|---|---|---|
| AI call failure (generation) | Uses the default Batoen | No error is shown (it becomes the same default Batoen) |
| AI call failure (modification) | The original pencil remains. The count increases | No error is shown (the user notices because nothing changes) |
| Nonexistent ID | 404 | The front end shows the detail in a `toast` |
| Modification count exceeded | 409 | Shows "The pencil became too short!" |
| Operation after the battle ended | 409 | The front end shows a `toast`. Buttons are disabled after the end |
| No stock / already swapped | 400 | Normally does not happen because the front end disables the buttons |
| Input format error | 422 | The front end shows the detail |
| Image generation failure (Bedrock error, filter, contract problem) | 502 | The front end shows the detail in a `toast` ("Image generation failed", etc.). The Lambda log shows the image generation failure message and its cause |
| Unexpected exception | 500 | The front end shows "Communication failed (500)" |

The front end's `api()` reads the JSON `detail` when `!res.ok` and throws it as an `Error`. `withLoading()` converts the exception into a `toast` and returns `null`.

## 11. Known Issues and Differences from the Basic Design

| # | Content | Relation to the Basic Design |
|---|---|---|
| 1 | Character images were implemented with Stable Image Core in us-west-2, not Nova Canvas (2026-11-12). On the review screen, they are generated automatically on each generation and modification (can be turned off with the checkbox). Images are not stored, are held in the browser's memory, and are used as the icon on the battle screen. The opponent's (CPU's) illustration is not created | Basic Design 7.3 has been updated to match the implementation |
| 2 | Modifying does not change the look (color, shape) of the 3D pencil | The Basic Design assumed a "sharpening" effect. Not done / **Resolved (2026-11-12, implementation for the requirements)** |
| 3 | After a pencil swap, the 3D pencil is not updated, and only the name and character display change | Insufficient handling |
| 4 | There is no 3D pencil or character display on the CPU side (`stage-battle-cpu` is unused) | The "opponent's pencil" in Basic Design 4 (S-04) is not done / **Resolved (2026-11-12, implementation for the requirements)** |
| 5 | When the AI fails, the modification count increases | Not decided as a specification. Considering a fix |
| 6 | `CommandIn.pencil_id` is unused | Considering removal |
| 7 | The expression for `turn_limit_reached` in `roll` is redundant and is not used by the front end | Considering cleanup |
| 8 | DynamoDB TTL is disabled (DISABLED), so battle data accumulates | An operational issue |
| 8-2 | There is a field for the remaining modification count ("3 left"), but the JS does not update it, so it always shows "3 left" | Does not meet the display requirement of the Basic Design / **Resolved (2026-11-12, implementation for the requirements)** |
| 9 | No exclusive control for concurrent requests to the same battle | Acceptable because of the single-player assumption |
| 10 | Improvement of the battle screen's background and camera angle (the look of rolling) is not done | Corresponds to the simple version of F-08 in the Basic Design / **Resolved (2026-11-12, implementation for the requirements)** |
| 11 | Basic Design 3.2 assumes creation through the Amplify backend (CDK), but currently the Lambda function `battoen-api` and the HTTP API already exist, and GitHub Actions updates their function code and Amplify. Whether they are managed by CDK is unconfirmed | Align the procedure description with reality |
| 12 | There is no code that draws to the character Canvas (`char-canvas`) on the review screen, so it stays blank until an image is generated | Requirement ①. The Basic Design assumed "art generated on Canvas" / **Resolved (2026-11-12, implementation for the requirements)** |
| 13 | CSS is undefined for the following classes in the HTML: `desk-bg` `battle-stages` `battle-stage-wrap` `stage-label` `char-card` `fighter-char-mini` `pencil-length-*` `boost-indicator`. As a result, the desk background, the opponent's frame, the pencil length gauge, and the BOOST display do not work | Requirements ①③④⑥. `app.js` also has no code that updates them / **Resolved (2026-11-12, implementation for the requirements)** |
| 14 | The modification prompt (`REVISE_PROMPT`) has no instruction to "change move names" or "show what changed", and the front end has no diff display | Requirement ②. Whether the names change depends on the AI / **Resolved (2026-11-12, implementation for the requirements)** |
| 15 | The 3D pencil has a single `PencilView` instance and can be shown in only one place at a time. To place the opponent's pencil, instances must be separated or the drawing target must be switched | Requirement ④ / **Resolved (2026-11-12, implementation for the requirements)** |
| 16 | The `/ 20` in "TURN n / 20" on the screen is a fixed HTML value and is not linked to `schemas.MAX_TURNS` | Requirement ⑧. When changing the value, fix both |

## 12. Deployment Design (`.github/workflows/deploy.yml`)

- **Triggers**: push to `main` (changes to `backend/**` `frontend/**`) and manual run (`workflow_dispatch`). `concurrency` limits simultaneous runs to one.
- **Jobs**
  1. `test`: With Python 3.14, `pip install -r requirements.txt pytest httpx2` → `pytest -q`
  2. `deploy-backend` (needs: test, environment: production):
     - Gets AWS credentials through OIDC (role `AWS_ROLE_ARN`)
     - Builds dependencies for Lambda with `pip install --platform manylinux2014_x86_64 --only-binary=:all:` and zips them together with `backend/app`
     - `aws lambda update-function-code` → waits until `function-updated`
  3. `deploy-frontend` (needs: test, environment: production):
     - Zips `frontend/` (no build step)
     - `aws amplify create-deployment` → PUTs the zip to the returned URL → `start-deployment` → waits up to about 10 minutes for `SUCCEED`
- **Required repository variables**: `AWS_ROLE_ARN`, `LAMBDA_FUNCTION_NAME` (`battoen-api`), `AMPLIFY_APP_ID` (`d1g221eeyqz2yx`), and optionally `AWS_REGION`
- **IAM (OIDC trust policy)**: The trust policy of role `kiro-2026` allows the sub from this repository (`TetsuSuzu/Re-BATEN`) (added on 2026-11-10). The permission for the old repository name has been removed.
- **Connection check**: `aws-connect.yml` runs `sts get-caller-identity` to check the OIDC connection.

## 13. Test Design

### 13.1 Back End

Run: `cd backend && python -m pytest -q`. It does not connect to anything external (AWS). Some tests use `hypothesis` for property-based testing.

| File | Target | Main points |
|---|---|---|
| `tests/test_ai.py` | `ai.py` | Excludes reasoning blocks, uses the model's output on success, retry and fallback on failure, the modification prompt instructs renaming of moves |
| `tests/test_api.py` | The whole API | Fallback on generation, progressing a battle to the end, the HTTP API event for the Lambda handler, 404 for nonexistent IDs, behavior when modification fails |
| `tests/test_engine.py` | `engine.py` `pencil.py` | Boost is consumed by an attack, boost cap, handling of heal and miss, correction of out-of-range values, detection of missing faces, simultaneous application and draw, rejection of ended battles, a battle always ends |
| `tests/test_commands.py` | Commands | Swap only once, swap does not advance the turn, surrender causes a loss |
| `tests/test_image.py` | `image.py` and the image API | Returns an image on success, handling of content filter and API errors, 404 and 502, JPEG data URL |
| `tests/test_bug_condition.py` | Spec `character-generation` | Bug condition exploration (monster generation fixed to humanoid, image cut off) |
| `tests/test_preservation.py` | Spec `character-generation` | Existing generation and display behavior does not change with the fix |
| `tests/test_prompt_revert.py` | Spec `character-generation` | The prompts match those before commit 9706b24, except for the additions of `character-theme-alignment-fix` |
| `tests/test_prompt_preservation.py` | Spec `character-generation` | Behavior does not change when the prompt strings are reverted |
| `tests/test_theme_alignment.py` | Spec `character-generation` | Bug condition exploration (the theme is not reflected in the character's name, description, image, and modification). Records the prompts by replacing `invoke` |
| `tests/test_theme_preservation.py` | Spec `character-generation` | Behavior other than theme reflection does not change |

### 13.2 Front End

Run: `cd frontend && npm install && npm test` (vitest, jsdom, fast-check). `package.json` is only for the tests and is not used to run the app.

| File | Target | Main points |
|---|---|---|
| `tests/pencil-mount-preservation.test.js` | `app.js` (with `i18n.js`, `battle-plan.js`, `session.js`, `index.html`) | Three.js is stubbed (it is delivered by CDN through the import map and is not in `node_modules`). Checks through the DOM that the pencil display on the battle screen and the other elements of the review screen are preserved |
| `tests/helpers.js` | Test helpers | |

Visual checks (rolling motion, effects, layout) are still done manually in a browser.

## 14. Front-End Details

### 14.1 Screens

| ID | Element | Main processing |
|---|---|---|
| S-01 `screen-title` | Title | "Start" goes to S-02 (`data-go`) |
| S-02 `screen-theme` | Theme input, generation | `generate-btn` → `POST /api/battle-pencils` → S-03 |
| S-03 `screen-confirm` | Pencil review, modification, image generation, battle start | `revise-btn` (modify. The before/after difference is built by `faceDiff`, and changed faces get "改"), `auto-art` and `image-btn` (automatic generation and regeneration of the illustration. `requestArt()` calls `POST /api/battle-pencils/{id}/image` and shows the result in the background (`--art`) of `stage-confirm`), `pencil-length-*` (pencil length. `renderLength()` updates the remaining count and disables the modify button at 0), `start-btn` (start battle) → S-04 |
| S-04 `screen-battle` | Desk background (`desk-bg`), the player's and opponent's 3D pencils (`stage-battle-player` / `stage-battle-cpu`), characters (`fillFighter`), HP gauges, turn banner, move activation result popup, log, commands | See 14.2 below |
| S-05 `screen-result` | Win/lose, number of turns, play again | `again-btn` → S-02 |

### 14.2 Battle Progression (`takeAction`)

The flow of one turn is as follows. A plan (`BattlePlan.planTurn`) is built, and `runPlan` replays the Phases (the turn of each acting side) in order.

1. Call the API (roll or command)
2. Build the plan. The order is the player's Phase, then the CPU's Phase only if the CPU acted
3. For each Phase, add a turn highlight to the acting side and update the turn banner ("Your turn!" / "CPU's turn". `BANNER_TEXT`). No popup (the old turn cut-in) is shown to indicate "Your turn!" or "CPU's turn"
4. Roll Phase: roll the pencil (`ROLL_MS` = 1100) → show the move activation result popup (`SKILL_POPUP_MS`. Currently 2200) → append one battle log entry at the same timing as the popup is removed → move effect (up to `EFFECT_MAX_MS` = 1500) → gap (`GAP_MS` = 50)
5. Phases for item use, swap, and surrender: no popup is shown. The battle log is appended at the start of the Phase, and only the HP effect is played
6. Reflect the state (HP, turn count, remaining items)
7. If the battle has ended, wait `ENDING_DELAY_MS` (700) after the last Phase and go to the result screen. If it continues, return the banner to "Your turn!"

Move activation result popup (Skill_Result_Popup):

- Content: the display name of the acting side (You / CPU), face number, move name, and effect ("{n} damage", "recovers {n} HP", "strengthens the next attack", "nothing happens"). Items that cannot be obtained show "Unknown". Colors differ between the player and the CPU.
- Position: regardless of which side acted, at the vertical and horizontal center of `.desk-bg` (the desk background). It is placed in `#effect-layer` (it does not block operation). It does not overlap `.battle-hp-area`. When `.desk-bg` is small, it shrinks by `max-width` / `max-height`, and only the move name is shown truncated.
- Only one is shown at a time. On failure or a 5-second (`POPUP_TIMEOUT_MS`) timeout, it is removed and the log is appended. When the battle is decided, it is removed before the result screen.
- The area that permanently showed the move activation result (the old `.roll-result-area`) was removed.
- The popup calculations (display model, placement, duration estimate) are in `battle-plan.js`, and the drawing is in `showSkillPopup` / `clearSkillPopups` in `app.js`.
- The CPU acts on "roll" and "item use". The CPU does not act on "swap" and "surrender".
- Buttons are disabled during actions (`busy`).
- Whether buttons are enabled or disabled is decided by `renderCommands()` (disabled when the battle ended, during an action, or when stock is 0).

### 14.3 3D Pencil (`pencilView`)

- Draws a hexagonal pencil with Three.js. Text for each face is not drawn, and the colors are fixed (the materials `wood` `tipWood` `lead` `eraser`). The pencil length is changed with `setShave(count)`, and gets shorter by `SHAVE_STEP` (0.15) per modification (the lower limit is 40% of the original).
- `mount(container)` specifies where to display it. `roll(face)` rolls so that face lands on top (a Promise). `showFace(n)` turns toward a face.
- There are two instances. `pencilView` (the player's) is shared by switching the display target between the review screen (`stage-confirm`) and the battle screen (`stage-battle-player`), and `cpuView` (the opponent's) is used for `stage-battle-cpu` on the battle screen.
- The camera is positioned looking down at an angle (`position (0, 3.0, 5.2)`, `fov 40`). When the frame's aspect ratio is under 2 (left and right on the battle screen), the position is pulled back by 1.35 times so the pencil is not cut off.
- While on a hidden screen, the frame size is 0 and `resize()` does nothing. Therefore the size is recalculated with `refreshViews()` after the screen is shown.
- The desk in the background is made with CSS (the wood-grain gradient of `.desk-bg`), not Three.js, and the shadow at the base is drawn with `.battle-stage-wrap::after`.

## 15. Operations Notes

- Checking state: In the DynamoDB table `battoen-state`, look at records whose `pk` starts with `battle#` / `pencil#`.
- Checking deployment: Use `gh run list --branch main` to see the Deploy result. After deploying Lambda, check the last update time with `get-function-configuration`.
- Enabling image generation: Stability AI models go through AWS Marketplace, so at first a user with Marketplace permissions must call it once in Bedrock in us-west-2 (Playground, etc.). If this is not done, the Lambda log shows `AccessDeniedException` (Marketplace permission), and the API returns 502. After completion, it may take a few minutes to take effect. It is complete when `agreementAvailability` becomes `AVAILABLE` with `aws bedrock get-foundation-model-availability --model-id stability.stable-image-core-v1:1 --region us-west-2`.
- Image generation cost: $0.04 per success. In Cost Explorer, check the service "Amazon Bedrock" and the region us-west-2.
- Isolating failures: AI failures fall back, so they are hard to notice on screen. Check the Lambda log (CloudWatch Logs) for the Batoen generation failure message.

## 16. Implementation Mapping of Input Requirements

This maps the 9 items of "12. Status of Input Requirements" in the Basic Design Document to implementation locations and parameters (○: done). ①②③④⑥ were implemented on 2026-11-12.

| # | Status | Implementation location | Parameters and behavior | Limitations |
|---|---|---|---|---|
| ① | ○ | `requestArt` `setArt` `autoArt` in `app.js`, `auto-art` `image-btn` in `index.html`, `.confirm-stage.has-art` in `styles.css`, `image.py` | Automatically calls `POST /api/battle-pencils/{id}/image` right after generation and after modification. `artToken` discards stale responses. On failure it shows a message and keeps the previous image. In battle, `fillFighter` uses it for the icon | $0.04 per image. Not stored, so it disappears on reload. There is no illustration for the opponent |
| ② | ○ | `ai.REVISE_PROMPT`, `faceDiff` `renderFaces` in `app.js` | The prompt instructs renaming of moves. Changed faces show `.changed` (a yellow border) and "改", `old name → new name`, and `type (power) → type (power)　▲/▼ difference`. A `toast` is shown when nothing changed | Whether the move names change depends on the AI's output |
| ③ | ○ | `PencilView.setShave`, `SHAVE_STEP` = 0.15, `renderLength`, `schemas.MAX_REVISE_COUNT`, `main.revise_pencil` | Length = original length × max(0.4, 1 − 0.15 × count). Gauge width = remaining count ÷ limit. The limit is 3, and the modify button is disabled at 0. The server rejects excess with 409 | The only visual change is length. The count also increases when the AI fails |
| ④ | ○ | `cpuView` (the second `PencilView`), `fillFighter`, `stage-battle-cpu` `*-char-mini` in `index.html`, `.fighter-char-mini` in `styles.css` | Shows the opponent's pencil in `stage-battle-cpu`, and on a roll calls `cpuView.roll(res.cpu.face)`. The character shows icon, name, and description | On item-use turns, the opponent does not roll because the face it landed on is not in the API result |
| ⑤ | ○ | `takeAction`, `setBanner` in `app.js`, `.turn-banner` in `styles.css` | The banner is updated for each Phase, and a roll goes in the order "roll the pencil → move activation result popup → append log → effect" (chapter 14.2). Operations are disabled while `busy` | Internally applied simultaneously |
| ⑥ | ○ | `.desk-bg` `.battle-stage-wrap::after` in `styles.css`, the camera of `PencilView` | Wood-grain desk background. The camera looks at `(0, -0.1, 0)` from `(0, 3.0, 5.2)` (at an angle from above). Pulls back by 1.35 times when the aspect ratio is under 2. `.battle-stage` has a transparent background to show the desk | Expressed with a CSS background and shadow (not a 3D desk) |
| ⑦ | ○ | `.hp-gauge-track` `.hp-gauge-num` in `styles.css` | Height 34px, number 1.8rem (1.5rem on smartphones), `transition: width 0.8s` | |
| ⑧ | ○ | `schemas.MAX_TURNS`, `engine._judge` | Maximum 20. When reached, HP is compared. Turns on which an item is used are also counted | `/ 20` is a fixed value (#16) |
| ⑨ | ○ | `main.execute_command`, `sendCommand` in `app.js` | Healing potion ×2 (+30), power stone ×1 (+20, cap 30), pencil swap ×1 (does not consume a turn), surrender (loss). Details in 6.5 | After a swap, the 3D pencil's look is not updated (#3) |

## 17. Generative AI Specification (Models, Parameters, Code)

The app uses generative AI in only two places: (1) generating and modifying the Batoen (text), and (2) generating the character image. The progression of the game (random numbers, damage, CPU actions) does not use AI and is decided by `random.Random` and rules.

### 17.1 Models and Parameters

| Item | Generation and modification (text) | Character image |
|---|---|---|
| Model | Anthropic Claude Haiku 5.5 | Stability AI Stable Image Core 1.0 |
| Model ID | `jp.anthropic.claude-haiku-5-5` (inference profile) | `stability.stable-image-core-v1:1` |
| Environment variables to set | `BEDROCK_MODEL_ID` (default is the value at left) | `IMAGE_MODEL_ID` (default is the value at left), `IMAGE_BEDROCK_REGION` (default `us-west-2`) |
| Region | ap-northeast-1 (Tokyo) | us-west-2 (Oregon) |
| Calling API | `converse` of `bedrock-runtime` | `invoke_model` of `bedrock-runtime` |
| Main parameters | `maxTokens` = 3000. `temperature` is not specified (deprecated for this model) | `aspect_ratio` = `1:1`, `output_format` = `jpeg`, with `negative_prompt` |
| Input | The theme (1 to 40 characters), or "current Batoen JSON + instruction (1 to 200 characters)" | An English prompt built from the character name and description |
| Output | JSON (Batoen definition). Extracts from `{` to `}` and validates | JPEG (Base64). Returned as a data URL (not stored) |
| On failure | Retry only once. If it fails twice, generation returns `DEFAULT_PENCIL` and modification returns the original pencil | No retry, returns 502 |
| Execution role permission | `bedrock:InvokeModel` (Claude's inference profile and foundation model) | `bedrock:InvokeModel` (only the target model in us-west-2) |
| Price | Not confirmed (not investigated in this document) | $0.04 per image (confirmed with the AWS Price List API) |
| Prerequisites | In Tokyo it is called through the inference profile. Anthropic may require an application for the purpose of use the first time | First call by a user with AWS Marketplace permissions (operations notes in chapter 15) |

### 17.2 Prompts (`ai.py`)

The prompts in the source code are written in Japanese. They are shown here in English translation.

Generation (`SYSTEM_PROMPT`):

```text
You are an assistant that creates characters for the early-Heisei "Battle Pencil (Batoen)".
From the theme, create a character and moves for the 6 faces of a hexagonal pencil, and output only the following JSON format. Do not write any explanation.

{
  "name": "Batoen name",
  "character": { "name": "Character name", "description": "Short description" },
  "hp": 100,
  "faces": [
    { "face": 1, "name": "Move name", "type": "attack", "power": 15, "text": "Description of the effect" }
  ]
}

Rules:
- faces must include all six faces numbered 1 to 6.
- type is one of attack / heal / miss / boost.
- power is an integer. attack is 0 to 30, heal is 0 to 20, boost is 0 to 15, miss is 0.
- Spread attack, heal, miss, and boost in a balanced way so that it is playable.
```

The user input is `Theme: <input>` (Japanese: `テーマ：<入力>`).

Modification (`REVISE_PROMPT`):

```text
Modify the following Batoen JSON according to the user's instruction.
Output the whole result after the change, in the same JSON format only. Do not write any explanation.
The rules are the same as for generation (faces include all of 1 to 6, keep to the ranges of type and power).

Rules for modification:
- For faces changed to fit the instruction, also give a new move name (name) and effect description (text) that match the content. Do not keep the move name the same as before the change.
- Leave faces that were not changed as they are.
- When the instruction changes the character's appearance or setting, also update the name and description of character.
```

The user input is `Current Batoen: <JSON>` and `Instruction: <input>` (Japanese: `現在のバトエン：<JSON>` and `指示：<入力>`).

The English modification prompt (`REVISE_PROMPT_EN`) also requires at least one face to change, even for instructions about the character's look (for example "make it look stronger"). It also asks for short text (move name up to 20 characters, effect text up to 60, character description up to 120) and single-line JSON without indentation or code fences. For English, the current Batoen is sent as JSON without whitespace to reduce tokens.

Image (`image.build_prompt` and `NEGATIVE_PROMPT`):

```text
Illustration of a character for a 1990s Japanese battle pencil toy: <character name>. <description>. colorful, cute, anime style, centered, plain background
negative_prompt: text, letters, watermark, signature, blurry, low quality
```

### 17.3 Calling Code

Text generation (`backend/app/ai.py`). The client for the Tokyo region is reused.

```python
MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "jp.anthropic.claude-haiku-5-5")

def bedrock_invoke(system: str, prompt: str) -> str:
    response = _client().converse(
        modelId=MODEL_ID,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        # temperature is not specified because it is deprecated for this model
        inferenceConfig={"maxTokens": 3000},
    )
    # Depending on the model, a reasoning block may come first, so collect only text blocks
    blocks = response["output"]["message"]["content"]
    return "".join(block["text"] for block in blocks if "text" in block)

def _ask_with_retry(system, prompt, invoke, fallback):
    # If the output cannot be parsed as JSON, regenerate only once. If it still fails, return fallback.
    for attempt in range(2):
        try:
            text = invoke(system, prompt)
            return normalize_pencil(_extract_json(text))
        except Exception as error:
            logger.warning("Batoen generation failed (attempt %d): %s", attempt + 1, error)
    return fallback
```

Image generation (`backend/app/image.py`). A separate `us-west-2` client is created.

```python
IMAGE_MODEL_ID = os.environ.get("IMAGE_MODEL_ID", "stability.stable-image-core-v1:1")
IMAGE_REGION = os.environ.get("IMAGE_BEDROCK_REGION", "us-west-2")

def generate_image(pencil, invoke=None) -> bytes:
    invoke = invoke or _bedrock_invoke_image
    body = {
        "prompt": build_prompt(pencil),
        "negative_prompt": NEGATIVE_PROMPT,
        "aspect_ratio": "1:1",
        "output_format": "jpeg",
    }
    try:
        result = invoke(body)
    except Exception as error:
        raise ImageGenerationError("Image generation failed") from error
    finish = (result.get("finish_reasons") or [None])[0]
    images = result.get("images") or []
    if finish or not images:   # excluded by the content filter, etc.
        raise ImageGenerationError("Could not generate an image")
    return base64.b64decode(images[0])

def _bedrock_invoke_image(body: dict) -> dict:
    response = _client().invoke_model(
        modelId=IMAGE_MODEL_ID,
        body=json.dumps(body),
        accept="application/json",
        contentType="application/json",
    )
    return json.loads(response["body"].read())
```

(The code comments and error messages in the source are in Japanese. They are translated here.)

### 17.4 Handling of AI Output

- AI output is not trusted and is always validated and corrected with `pencil.normalize_pencil` (chapter 9). All faces 1 to 6 must be included. An out-of-range type becomes `miss`. Power is clipped to the cap for each type (attack 30 / heal 20 / boost 15 / miss 0). `hp` is always 100, and names and similar fields are truncated by length.
- The CPU's pencil is not made by AI. It is chosen at random from the 3 built-in ones (`presets.CPU_PENCILS`), to keep generation cost down.
- Random numbers (the face to roll, the CPU's action, the pencil to swap to) are decided by the server's `random.Random`. AI is not used.
