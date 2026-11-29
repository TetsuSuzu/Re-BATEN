# Re-BATEN (Battle Pencil Revival)

Submission for [Kiroween 2026](https://kiroween.devpost.com/).

## Overview

A web game for PC browsers that revives "Battle Pencil" (Batoen), which was popular among elementary school children in Japan in the early Heisei era, using generative AI.

1. The player enters a theme such as "the school principal" or "a cat that controls fire".
2. The AI (Claude) generates a character, HP, and moves for the 6 faces of a hexagonal pencil, and a character image is also created (Stable Image Core).
3. The player can modify the moves with natural language such as "make it look stronger" (up to 3 times. The 3D pencil gets shorter with each modification).
4. The player battles the CPU with the finished Batoen. Rolling the pencil triggers the move on the face that lands up (attack, heal, boost, or miss). The battle continues until HP reaches 0 or 20 turns are reached.

Besides "roll the pencil", the battle offers a healing potion, a power stone, a pencil swap, and surrender. The UI supports Japanese and English.

## Category

Resurrection (reviving a childhood game)

## Demo

- Live app: https://main.dewsav6wh67rw.amplifyapp.com
- Demo video (under 3 minutes, YouTube): <https://youtu.be/KSdH0SdpNCg>
- Test account: not needed (there is no login)

## Tech Stack

| Area | Technology |
|---|---|
| Front end | HTML / CSS / JavaScript, Three.js (3D hexagonal pencil). Served by Amplify Hosting |
| Back end | FastAPI (Python 3.14) + Mangum on AWS Lambda, behind API Gateway (HTTP API) |
| Text generation | Amazon Bedrock (Claude Haiku 5.5, Tokyo region) |
| Image generation | Amazon Bedrock (Stable Image Core 1.0, us-west-2) |
| State storage | DynamoDB (memory when `BATTOEN_TABLE` is not set) |
| CI/CD | GitHub Actions (test → Lambda deployment → Amplify deployment. Connects to AWS through OIDC) |

Game progression (random numbers, damage, CPU actions) does not use AI and is decided by server-side rules. AI output is always validated, and the move types and power values are corrected to stay within the limits. When an AI call fails, the game can still be played with a built-in Batoen.

See [docs/architecture.drawio](docs/architecture.drawio) for the architecture diagram.

## Setup

Requirements: Python 3.14, and Node.js (only to run the front-end tests).

```bash
git clone https://github.com/TetsuSuzu/Re-BATEN.git
cd Re-BATEN
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt pytest httpx hypothesis
```

Secrets (API keys, AWS credentials, etc.) are read from environment variables or a local `.env` file. These files are git-ignored and must never be committed.

### Main environment variables

| Variable | Default | Description |
|---|---|---|
| `BATTOEN_TABLE` | not set | When set, state is saved to DynamoDB. When not set, state is kept in memory and no connection to AWS is made |
| `BEDROCK_MODEL_ID` | `jp.anthropic.claude-haiku-5-5` | Model for text generation (inference profile) |
| `IMAGE_MODEL_ID` | `stability.stable-image-core-v1:1` | Model for image generation |
| `IMAGE_BEDROCK_REGION` | `us-west-2` | Region for image generation |
| `AWS_REGION` | `ap-northeast-1` | Region for text generation and DynamoDB |

## Usage

### Back-end tests

These do not connect to AWS.

```bash
cd backend
python -m pytest -q
```

### Front-end tests

```bash
cd frontend
npm install
npm test
```

### Run the API locally

```bash
cd backend
pip install uvicorn
uvicorn app.main:app --reload
```

Open `http://localhost:8000/docs` for the list of APIs and a screen to try them out. Generation, modification, and image generation need AWS credentials that can call Bedrock. Without credentials, generation and modification fall back to a built-in Batoen, and image generation returns 502.

The front end assumes that `/api/*` is sent to the same origin. In production, Amplify rewrites it to API Gateway. Locally, the API server does not serve the front end, so use the [live app](#demo) to play through a whole match.

### Prerequisite for image generation

Stability AI models go through AWS Marketplace, so a user with Marketplace permissions must call the model once in Bedrock in us-west-2 the first time. See "15. Operations Notes" in [docs/detailed-design.md](docs/detailed-design.md) for details. Each image costs $0.04.

## Documentation

| File | Content |
|---|---|
| [docs/input-prompt.md](docs/input-prompt.md) | The original request from the planning stage |
| [docs/basic-design.md](docs/basic-design.md) | Basic Design Document |
| [docs/detailed-design.md](docs/detailed-design.md) | Detailed Design Document |
| [docs/architecture.drawio](docs/architecture.drawio) | Architecture diagram |

## How Kiro was used

`.kiro/specs/` holds a spec (requirements, design, and tasks) for each feature addition and bug fix.

| Spec | Content |
|---|---|
| `battle-presentation` | Battle screen presentation: turn display, effects, move result popup, layout
| `ui-localization` | Japanese and English support for the UI, API messages, and AI generation
| `character-generation` | Character generation, revision, image generation, and the confirm screen display

`.kiro/steering/` holds steering files that give Kiro the project context in every session. They were written from this README and the documents in `docs/`.

| Steering | Content |
|---|---|
| `product.md` | Product overview, game flow, game rules, and product principles (no AI in game progression, always validate AI output, playable when AI fails) |
| `tech.md` | Tech stack, environment variables, commands, rules for calling Bedrock, coding conventions, security, and deployment |
| `structure.md` | Directory structure, screens, APIs, DynamoDB keys, places to update together when making a change, and how specs are managed |

`.kiro/hooks/` holds agent hooks that run automatically during a Kiro session.

| Hook | Trigger | Content |
|---|---|---|
| `sync-docs-with-source` | When the agent finishes a turn (`Stop`) | If the turn changed source code in `backend/app/`, `frontend/`, or `.github/workflows/`, Kiro checks `git diff` and updates `docs/` and this README to match the implementation. Intentional differences from the basic design go to section 11 of `docs/detailed-design.md`. It does nothing when no source changed. `docs/input-prompt.md` is never edited. |
| `run-tests-on-source-change` | When the agent finishes a turn (`Stop`) | If the turn changed files in `backend/` or `frontend/`, Kiro runs `python -m pytest -q` (back end) and/or `npm test` (front end) for the changed side. On failure it fixes the cause and reruns until the tests pass. It does not delete, skip, or loosen tests to make them pass, and it does nothing when no source changed. |

## Project Structure

```text
Re-BATEN/
├── .github/workflows/  deploy.yml (test and deploy), aws-connect.yml (OIDC connection check)
├── .kiro/specs/        Kiro specs (requirements, design, tasks)
├── .kiro/steering/     Kiro steering files (product, tech, structure)
├── .kiro/hooks/        Kiro agent hooks (sync-docs-with-source, run-tests-on-source-change)
├── backend/
│   ├── app/            FastAPI, AI integration, image generation, battle engine, storage, i18n
│   ├── tests/          pytest
│   └── requirements.txt
├── frontend/           index.html, app.js, styles.css, 3D pencil with Three.js, i18n, tests
├── docs/               Design documents, architecture diagram
└── README.md
```

## License

MIT License. See [LICENSE](LICENSE).


[demoVideoLink]: https://youtu.be/KSdH0SdpNCg