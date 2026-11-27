## Introduction

対戦画面（S-04 `screen-battle`）の演出に関する要件。対象は `frontend/app.js`、`frontend/battle-plan.js`、`frontend/styles.css`、`frontend/index.html`。ターンの進行、技発動結果のポップアップ、攻撃・回復・強化・ミスのエフェクト、HP とログの更新、画面レイアウトを扱う。手番はターンバナーと Active_Highlight で示し、技の結果は Skill_Result_Popup とバトルログに出す。

