# Kiroween-DXC-2026

Submission for [Kiroween 2026](https://kiroween.devpost.com/).

## Overview

<!-- TODO: One paragraph describing what the app does, who it is for, and the problem it solves. -->

## Category

<!-- TODO: Resurrection / Frankenstein / Skeleton Crew / Costume Contest -->

## Demo

- Live app: <!-- TODO: URL (must stay free to use until the judging period ends) -->
- Demo video (under 3 minutes, YouTube): <!-- TODO -->
- Test account (if login is required): <!-- TODO: describe how to log in; never commit real passwords -->

## Setup

Requirements: Python 3.11 or later.

```bash
git clone https://github.com/TetsuSuzu/Kiroween-DXC-2026.git
cd Kiroween-DXC-2026
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then fill in your own values
```

Secrets (API keys, passwords, AWS credentials) are read from environment variables or a local `.env` file. These files are git-ignored and must never be committed.

## Usage

<!-- TODO: How to run the app, with a short example. -->

## How Kiro was used

<!-- TODO: Describe concretely what was used in Kiro, for example specs for requirements, design, and tasks; agent hooks; steering files; MCP servers; Vibe or Spec mode. -->

The `.kiro/` directory contains:

- `specs/`: requirements, design, and tasks
- `hooks/`: agent hooks
- `steering/`: product, tech, and structure guidance

## Project structure

```text
Kiroween-DXC-2026/
├── .kiro/          Kiro specs, hooks, and steering
├── src/            Application code
├── tests/          Tests
├── LICENSE         Open-source license
├── README.md
├── requirements.txt
└── .gitignore
```

## License

<!-- TODO: Choose MIT or Apache-2.0 and add the LICENSE file. -->
