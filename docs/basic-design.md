# Battle Pencil Revival (Web Game) Basic Design Document

- Version: v0.4 (reflects the implementation of input requirements ① to ⑨)
- Created: 2026-11-03
- Updated: 2026-11-12 (reflects the character image generation implementation and the status of input requirements ① to ⑨. ①②③④⑥ were implemented on 2026-11-12)
- Target: Kiroween 2026 entry
- Architecture diagram: [architecture.drawio](architecture.drawio)

> Written for: the developer, and the people who review the design for the contest judging

Note: In-game text (move names, character names, and UI labels) is in Japanese in the product. This document translates them into English and gives the original Japanese in quotes where it matters.

---

## 1. Purpose and Overview

Revive "Battle Pencil" (Batoen), which was popular among elementary school children in the early Heisei era, as a web game using generative AI. When the player enters a theme, the AI generates a Batoen with a character and moves on 6 faces, and the player can battle the CPU.

- Keep the basic fun of Batoen: roll a pencil and fight with the move on the face that lands up.
- Make the look an experience that combines a retro pencil with a modern digital game.
- The goal this time is not a finished product but an MVP: "create a Batoen and play one match against the CPU".

## 2. Scope

| Category | Content |
|---|---|
| Target | MVP (PC browser, 1 player, one match against the CPU) |
| Included | Theme input, AI generation, review, modification by natural language, 3D pencil, turn-based battle, win/lose result |
| Not included | User registration/login, ranking, player-versus-player battles, payments, smartphone support, persistent history |

## 3. System Architecture

See [architecture.drawio](architecture.drawio) for the diagram.

| Component | Role | Technology |
|---|---|---|
| Screen UI | Theme input, operations for reviewing and modifying the Batoen, dark + neon design | HTML / CSS / JavaScript |
| 3D hexagonal pencil | The 3D display that is the star of the game, rolling motion and move activation effects | Three.js |
| Battle screen | Display of HP, log, and turn progress | JavaScript |
| REST API | Receives requests from the front end | FastAPI (Python 3.14) running on Lambda, exposed through API Gateway |
| Batoen generation/modification service | Generates definitions from a theme, modifies them with natural language, calls image generation | Python |
| Battle engine | Rolls, damage calculation, CPU actions, win/lose judgment | Python (pure logic) |
| Session store | Holds the state during a battle | In-memory for the MVP (DynamoDB in the future) |
| Claude (Bedrock) | Generates Batoen definitions and modification proposals as JSON | Amazon Bedrock |
| Stable Image Core (Bedrock) | Generates character images (uses us-west-2 because Tokyo has no image generation model) | Amazon Bedrock (us-west-2 / Stability AI) |

### 3.1 Reasons for Technology Choices

- **Three.js**: Can display 3D in the browser alone and is sufficient for the MVP.
- **FastAPI**: A web API framework that runs on Python 3.14. Type hints validate JSON input and output, and it generates API documentation automatically (details in 3.3).
- **Amazon Bedrock**: Assuming AWS is used, text and image generation can be handled under one contract. Model availability differs by region. Text (Claude) uses Tokyo, and images (Stable Image Core) use us-west-2 (Oregon).
- **In-memory**: Prioritizes checking behavior in the MVP and postpones persistence.

### 3.2 Deployment Configuration (Amplify Plan)

- **Front end**: Delivered with Amplify Hosting. It is linked to GitHub, and a push to `main` triggers an automatic build and deployment. CloudFront is used internally by Amplify Hosting, so it is not created separately.
- **Back end**: FastAPI runs on Lambda, and API Gateway calls `/api/*`. Mangum is expected to be the adapter for Lambda.
- **CI/CD**: The front end is deployed automatically by Amplify Hosting. For the back end, API Gateway and Lambda are created by the Amplify backend definition (AWS CDK) and are likewise updated by push.
- **Session store**: Because the Lambda execution environment is replaced over time, state is saved to DynamoDB (table `battoen-state`) from the MVP onward. This is a change from the initial in-memory plan.
- **Images**: We confirmed that Nova Canvas is not available in Tokyo or us-east-1. There is no image generation model in Tokyo, and the only models that can generate new images from text are the Stability AI models in us-west-2 (Stable Image Core / SD 3.5 Large / Stable Image Ultra). We adopted **Stable Image Core**, the cheapest ($0.04 per image), and Lambda calls Bedrock in us-west-2. Images are not stored. They are included in the response as a JPEG data URL. S3 is not used. Note that for images, data is processed outside the Tokyo region (in the US) (see chapter 10).
- **Claude**: Direct on-demand specification is not possible in Tokyo, so the inference profile `jp.anthropic.claude-haiku-5-5` is used. `temperature` is not specified (deprecated for this model).
- **CPU pencils**: To reduce generation cost, the CPU picks from 3 built-in pencils.
- **Deployment target**: The region is ap-northeast-1 (Tokyo). The front end uses Amplify Hosting (manual deployment by zip), and the back end uses Lambda (Python 3.14 / Mangum) and an HTTP API. `/api/*` is forwarded to API Gateway by an Amplify rewrite.

### 3.3 FastAPI Overview

FastAPI is a framework for building web APIs in Python. It receives HTTP requests from the browser and returns processing results as JSON. In this project, it provides the REST API layer between the screen UI and the generation and battle logic.

- **Input/output validation with type hints**: When you write the shape of requests and responses as Python types, input that does not match the format is automatically returned as a 422 error. This suits keeping the shape of a Batoen definition (the moves on 6 faces, etc.).
- **Automatic API documentation**: Accessing `/docs` shows a list of all endpoints and a screen for trying them out. It can be used for judging and for checking behavior.
- **Support for asynchronous processing**: Handles processes with long wait times, such as AI requests, without blocking other requests.
- **Fit with Lambda**: Locally it starts with uvicorn, and on Lambda it runs through an adapter called Mangum. The same code is used in both.

The main uses are as follows (the API design is in chapter 8).

| Request | Role |
|---|---|
| `POST /api/battle-pencils` | Generate a Batoen from a theme |
| `POST /api/battles/{id}/roll` | Roll the pencil and return the result |

### 3.4 Architecture Diagram

The implemented configuration (as of 2026-11-12) is shown in Mermaid. For the draw.io version, see [architecture.drawio](architecture.drawio).

```mermaid
flowchart LR
  user["Player<br/>(PC browser)"]
  gh["GitHub Actions<br/>Deploy (connects to AWS via OIDC)"]

  subgraph AWS["AWS (ap-northeast-1)"]
    amplify["Amplify Hosting<br/>battoen-web<br/>(HTML / CSS / JS / Three.js)"]
    apigw["API Gateway (HTTP API)<br/>battoen-api"]
    lambda["Lambda: battoen-api<br/>FastAPI + Mangum (Python 3.14)"]
    ddb[("DynamoDB<br/>battoen-state")]
    bedrock["Amazon Bedrock<br/>Claude (jp.anthropic.claude-haiku-5-5)"]
  end

  subgraph AWSUS["AWS (us-west-2 Oregon)"]
    image["Amazon Bedrock<br/>Stable Image Core<br/>(character images)"]
  end

  user -->|"Fetch screens"| amplify
  user -->|"/api/* (Amplify rewrite)"| apigw
  apigw --> lambda
  lambda -->|"Save/fetch state (JSON)"| ddb
  lambda -->|"Generate/modify (converse)"| bedrock
  lambda -->|"Generate image (invoke_model)"| image
  gh -->|"Deploy zip (Lambda)"| lambda
  gh -->|"Deploy zip (Amplify)"| amplify
```

Flow of a turn (rolling the pencil):

```mermaid
sequenceDiagram
  participant U as Browser
  participant A as API (Lambda)
  participant D as DynamoDB

  U->>A: POST /api/battles/{id}/roll
  A->>D: Get battle#{id}
  A->>A: Both sides roll once and results are applied simultaneously
  A->>D: Save battle#{id}
  A-->>U: Results for player and CPU
  U->>U: Roll the pencil → own result → CPU's turn → CPU's result → next turn
```

## 4. Screen Layout

| No. | Screen | Main elements |
|---|---|---|
| S-01 | Title | Game title, "Start" button |
| S-02 | Theme input | Theme input field (examples: "school principal", "a cat that controls fire"), generate button |
| S-03 | Batoen review | 3D hexagonal pencil (with the character illustration in the background), pencil length (remaining modifications), list of the 6 moves (with before/after differences from modification), modification input field ("make it look stronger", etc.), illustration regeneration and auto-generation toggle, "Battle with this" button |
| S-04 | Battle | The player's and the opponent's (CPU) 3D pencils side by side on a desk, characters (icon, name, description), HP gauges (player, CPU), turn display (TURN n / 20), turn banner (Your turn / CPU's turn), commands (roll pencil, healing potion, power stone, swap pencil, surrender), result line, battle log, move effects |
| S-05 | Result | Win/lose display, "Play again" button |

## 5. Feature List

| ID | Feature | Overview | Priority |
|---|---|---|---|
| F-01 | Generation from a theme | When a theme is entered, the AI generates the character name, HP, and moves on 6 faces | Required |
| F-02 | Character image generation | Generates a character illustration and shows it as the pencil's background on the review screen. It is regenerated automatically on generation and after each modification (it can be turned off, and then generated manually with a button) (implemented) | Required |
| F-03 | Modification by natural language | Fixes the target moves and values with instructions such as "make it look stronger" | Required |
| F-04 | 3D pencil display | Shows a hexagonal 3D pencil and assigns a move to each face | Required |
| F-05 | Roll the pencil | When pressed, one face is chosen at random and the effect of its move is applied | Required |
| F-06 | Turn-based battle | The player and the CPU roll alternately, and the battle ends when HP reaches 0 | Required |
| F-07 | CPU battle | The CPU also rolls a pencil and acts through the same mechanism | Required |
| F-08 | Effects | Rolling motion, effects when a move activates, damage display | Semi-required (a simple version is acceptable) |
| F-09 | Regeneration | Generate again from the theme when the player dislikes the result | Optional |
| F-10 | Limit on modifications | Modification (sharpening the pencil) is allowed up to 3 times. Beyond that, it is rejected with 409 (implemented) | Added requirement ③ |
| F-11 | Limit on turns | Maximum 20 turns. When reached, the side with more HP wins, and equal HP is a draw (implemented) | Added requirement ⑧ |
| F-12 | Battle commands | Besides rolling the pencil, the player can choose a healing potion, power stone, pencil swap, or surrender (implemented) | Added requirement ⑨ |
| F-13 | Turn separation display | A turn banner and staged display separate the player's turn from the CPU's turn (implemented) | Added requirement ⑤ |
| F-14 | Emphasized HP gauge | Shown with a large gauge and large numbers (implemented) | Added requirement ⑦ |
| F-15 | Modification diff display | Moves changed by a modification get a "改" (modified) mark, with the before/after of the move name, type, and power. The AI is also told to rename moves when modifying (implemented) | Added requirement ② |
| F-16 | Shrinking pencil | The 3D pencil gets shorter with each modification, and a "pencil length" gauge shows the remaining count. The battle is also fought with the shorter pencil (implemented) | Added requirement ③ |
| F-17 | Opponent display | The battle screen shows the opponent's 3D pencil and character side by side, and the opponent also rolls a pencil (implemented) | Added requirement ④ |
| F-18 | Desk background | Makes it look like a pencil rolling on a desk. Adds an angled top-down view and a shadow for the pencil (implemented) | Added requirement ⑥ |

## 6. Game Rules (MVP Initial Values)

| Item | Value | Notes |
|---|---|---|
| Initial HP | 100 | Same for player and CPU |
| Number of faces | 6 | Each face of the hexagonal pencil holds one move |
| Face selection | 1 to 6 with equal probability | Decided by the rolling operation |
| Move types | `attack`, `heal`, `miss`, `boost` (strengthens the next attack) | 4 types |
| Attack power cap | 30 | Clipped to the cap on the server side |
| Heal amount cap | 20 | Clipped to the cap on the server side |
| Turn order | Shown on screen as alternating player → CPU | 1 turn = each side rolls once. The server applies both results simultaneously, and the screen displays them in stages in the order "Your turn → your result → CPU's turn → CPU's result" |
| Maximum turns | 20 | When exceeded, the side with more HP wins. Equal HP is a draw (prevents the match from dragging on with both sides healing) |
| Modification limit | 3 times | The idea is that the pencil gets shorter as it is sharpened. The 4th attempt is rejected with 409 |
| Items (initial count per match) | Healing potion ×2 (HP +30), power stone ×1 (next attack +20, boost capped at 30) | Using one consumes a turn, and the CPU also acts |
| Pencil swap | ×1 | Swaps to another built-in pencil. Does not consume a turn |
| Surrender | Anytime | Pressing it ends the match immediately as a loss |
| Win/lose | The player wins when the opponent's HP reaches 0 or less | If both reach 0 at the same time, it is a draw |

Because the AI generates move effects, the server always validates them. Moves with an out-of-range type and values above the caps are corrected. This prevents extreme imbalance.

## 7. AI Integration

### 7.1 Batoen Definition (shared by generation and modification)

The AI is made to output the following JSON format.

```json
{
  "name": "Principal Pencil",
  "character": {
    "name": "School Principal",
    "description": "A dignified principal who is good at long speeches"
  },
  "hp": 100,
  "faces": [
    { "face": 1, "name": "Long Morning Assembly", "type": "attack", "power": 15, "text": "Wears down the spirit with a long speech" },
    { "face": 2, "name": "Address", "type": "boost", "power": 10, "text": "Strengthens the next attack" },
    { "face": 3, "name": "Accidental Nap", "type": "miss", "power": 0, "text": "Nothing happens" },
    { "face": 4, "name": "Whistle", "type": "attack", "power": 20, "text": "Startles the opponent with a whistle" },
    { "face": 5, "name": "Tea Time", "type": "heal", "power": 10, "text": "Takes a break and recovers" },
    { "face": 6, "name": "Lecture", "type": "attack", "power": 25, "text": "Deals big damage with a long lecture" }
  ]
}
```

(The actual values are in Japanese. They are translated here for readability.)

- `face` is an integer from 1 to 6. All six must be included.
- `type` is one of `attack`, `heal`, `miss`, `boost`.
- `power` is an integer. The server clips it to the caps (attack 30 / heal 20).
- If the output cannot be parsed as JSON, regeneration is attempted only once. If it still fails, the built-in default Batoen is used.

### 7.2 Modification

- Input: the current Batoen JSON + the player's natural language instruction
- Output: JSON in the same format (the whole thing after the change)
- Validation: same as 7.1. Faces that were not changed keep their original values.

### 7.3 Character Image

- Model: Stable Image Core 1.0 (`stability.stable-image-core-v1:1`). Region: us-west-2 (Oregon).
- Input: a prompt built from the character name and description (anime style, plain background). A negative prompt excludes text, watermarks, and low quality. The aspect ratio is 1:1.
- Output: a JPEG image. The server receives it and returns it to the front end as `data:image/jpeg;base64,...`. It is not stored (to avoid the DynamoDB 400KB limit). What was about 4MB as PNG is kept to about 0.5MB as JPEG.
- Trigger: On the review screen, it is generated automatically right after the Batoen is generated and after every modification (switched by the "Generate automatically" checkbox. When off, only the "Regenerate illustration" button is used). Generation takes a few seconds, so the screen does not stop. It is generated in the background and swapped into the pencil's background when it arrives. It is also regenerated when only the moves change through a modification.
- Display: Used as the 3D pencil's background on the review screen, and as the player's round icon on the battle screen. The opponent's (CPU's) illustration is not generated, to keep costs down (it is shown as an initial-letter icon). After a pencil swap, the icon is changed to an initial-letter icon because the illustration no longer matches.
- On failure: Returns 502, and the front end shows an error. While there is no image, the game can still be played with the previous Canvas display.
- Cost: $0.04 per image (us-west-2, confirmed with the AWS Price List API). It does not change with image size or format. Because of automatic generation, a maximum of 4 images (about $0.16) are used for one generation plus 3 modifications.
- Prerequisite: Because this is a model through AWS Marketplace, a user with Marketplace permissions must call the model once in the account to enable it (it becomes enabled for the whole account).

## 8. API Design (MVP)

| Method | Path | Role |
|---|---|---|
| POST | `/api/battle-pencils` | Generate a new Batoen from a theme (F-01, F-02) |
| POST | `/api/battle-pencils/{id}/revise` | Modify with a natural language instruction (F-03) |
| POST | `/api/battle-pencils/{id}/image` | Generate a character image and return it as a data URL (F-02) |
| POST | `/api/battles` | Start a battle with a generated Batoen (F-06) |
| POST | `/api/battles/{id}/roll` | Roll. Decides the player's face, the CPU also rolls, and the result is returned (F-05, F-06, F-07) |
| GET | `/api/battles/{id}` | Get the battle state (for redrawing) |

Example `roll` response:

```json
{
  "player": { "face": 4, "name": "Whistle", "type": "attack", "damage": 20, "hp": 100 },
  "cpu":    { "face": 5, "name": "Tea Time", "type": "heal", "heal": 10, "hp": 100 },
  "turn": 2,
  "result": null
}
```

- Random numbers are decided on the server side. The front end only displays the result (to prevent cheating and keep battles consistent).
- Effects (such as the rolling time) are handled on the front end, and the result is shown after waiting for the API result.

## 9. Data Structures (Overview)

- **BattlePencil**: `id`, `theme`, `name`, `hp`, `faces[6]`, `character` (name and description. The image is not stored and is returned at each generation), `created_at`
- **Battle**: `id`, `pencil_id` (player), `cpu_pencil`, `player_hp`, `cpu_hp`, `turn`, `boost` (boost amount for the next attack), `log[]`, `result`

From the MVP onward, data is stored in DynamoDB (table `battoen-state`, partition key `pk`, values as JSON). The keys are `pencil#<id>` and `battle#<id>`.

## 10. Non-Functional Requirements

| Item | Policy |
|---|---|
| Response time | Generation and modification may take a few seconds to a dozen or so seconds. While generating, the player waits with a "Sharpening the pencil..." effect |
| Failure handling | If an AI call fails, the game can still be played with the built-in default Batoen |
| Usability | Targets PC browsers (latest Chrome / Edge) |
| Security | API keys and credentials are placed in environment variables or `.env` (gitignored). They are not written in code. For image generation, the Lambda execution role is allowed only `bedrock:InvokeModel`, limited to the target model in us-west-2 |
| Data location | Image generation prompts (character name and description) are processed by Bedrock in us-west-2 (US). If customer data is handled, the requirements must be checked |
| Cost | The AI is called as little as possible per generation or modification. An image costs $0.04. Automatic generation can be turned off with a checkbox on the screen |

## 11. Open Items and Next Steps

1. Confirm Bedrock models and regions (confirmed: Claude in Tokyo, Stable Image Core in us-west-2 for images)
2. Prototype check of the 3D pencil's look (hexagonal shape, neon color scheme)
3. Adjust the balance of move values after actually playing
4. Verify the Amplify plan: check the behavior of FastAPI on Lambda, how to define API Gateway and Lambda in the Amplify backend (CDK), and the IAM permissions for calling Bedrock from Lambda
5. Record the use of Kiro (creating specs, designs, and tasks). Reflect it in the README section "How Kiro was used"

## 12. Status of Input Requirements

This summarizes the implementation status of the 9 requirements raised at planning time (as of 2026-11-12). The legend is "○: done", "△: partly done", "×: not done". In the code check on 2026-11-12, ①②③④⑥ were either not done or only partly done. They were implemented the same day and are now all done.

The judgment is based on code review and visual checks in a browser (Playwright, with the API mocked). Checking every operation on the production API and Amplify will be done separately after each feature is merged.

| # | Requirement | Status | What is implemented | Notes and limitations |
|---|---|---|---|---|
| ① | Show the character image in the pencil's background after generation, and follow modifications | ○ | On the review screen, an illustration is generated automatically right after generation and after every modification, and is shown in the 3D pencil's background (F-02). When a modification changes the character's name or description, the image changes too. On the battle screen it is used as the player's icon | Costs $0.04 per image (can be turned off with the checkbox). Generation takes a few seconds, and the previous image is shown until the new one arrives. The opponent's (CPU's) illustration is not created |
| ② | Modifying changes the move names, and the change before and after is clear | ○ | The modification prompt instructs the AI to rename and re-describe the changed faces. Changed faces show "改" along with the before/after (▲▼) of the move name, type, and power (F-15). When nothing changes, the player is notified | Whether the move names actually change depends on the AI's output (instructed in the prompt but not verified) |
| ③ | Modifying (sharpening) changes the pencil's look. Set a limit on the number of modifications | ○ | With each modification, the 3D pencil gets 15% shorter (about 55% after 3 times), and the pencil length gauge and remaining count are updated (F-16). The limit is 3. Beyond it, the modify button is disabled and the server also rejects with 409 (F-10) | The only visual change is the length (color and shape do not change). The count still increases if the original pencil is returned because of an AI failure |
| ④ | Show the opponent's pencil and character on the battle screen too | ○ | The player's and the opponent's 3D pencils are placed side by side on a desk, and the characters (icon, name, description) and HP gauges are also placed left and right. The opponent also rolls a pencil (F-17) | The opponent's illustration is not created and is shown as an initial-letter icon. On turns where an item is used, the opponent's pencil does not roll (the face it landed on is not included in the API result) |
| ⑤ | Make the separation between the player's turn and the opponent's turn easy to see | ○ | The turn banner (purple "Your turn!", red "CPU's turn") switches, and the display proceeds in the order: own result → 0.7 s pause → CPU's turn display → 0.6 s pause → opponent's pencil rolls → CPU's result → 0.9 s pause. Buttons are disabled during actions (F-13) | Internally both results are applied simultaneously, and the CPU's "turn" is a display effect |
| ⑥ | Adjust the camera angle of the rolling scene and add a desk-like background | ○ | Added a wood-grain desk background, an angled top-down view, and a shadow at the pencil's base (F-18). When the frame is narrow, the camera pulls back so the pencil is not cut off | Not a 3D desk or shadow. It is expressed with a CSS background and shadow |
| ⑦ | Make the life gauge larger and the text larger | ○ | Gauge height 34px, HP number 1.8rem (1.5rem at smartphone width), gradient and gloss, 0.8-second increase/decrease animation (F-14) | |
| ⑧ | Decide a limit on the number of turns in a battle | ○ | Maximum 20 turns. When reached, the side with more HP wins, and equal HP is a draw. The screen shows "TURN n / 20" (F-11) | The "/ 20" on the screen is a fixed value in HTML, so it must be fixed by hand when the limit changes |
| ⑨ | Add commands other than "roll" (surrender, items, pencil swap) | ○ | Implemented healing potion, power stone, pencil swap, and surrender (F-12). The API is `POST /api/battles/{id}/command` (Detailed Design Document 6.5) | After a pencil swap, the 3D pencil's look is not updated (only the name and character display change) |

**Summary**: All 9 are ○. The remaining limitations are recorded in the "Notes and limitations" of each row and in "11. Known Issues and Differences from the Basic Design" in the Detailed Design Document.
