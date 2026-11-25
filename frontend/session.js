// Play_Session で蓄積されるプレイ状態の初期化。DOM・ネットワーク・localStorage には触れない。
// ブラウザでは window.Session、Node では module.exports で公開する。
(function (root) {
  "use strict";

  // 改造回数の上限の初期値（app.js の maxRevise の初期値と同じ）
  const DEFAULT_MAX_REVISE = 3;

  // Play_Session で蓄積される項目だけを持つ。Locale と Stored_Locale は含めない
  function initialPlayState() {
    return {
      pencilId: null, // 生成済みの鉛筆の ID
      pencil: null, // 生成済みの鉛筆
      reviseCount: 0, // 改造した回数
      maxRevise: DEFAULT_MAX_REVISE, // 改造回数の上限
      diff: null, // 改造前後の差分の元になる改造前の鉛筆（app.js の lastRevisePrev）
      image: null, // キャラクターのイラスト（data URL。app.js の artUrl）
      battleId: null, // 対戦の ID
      battle: null, // 対戦の状態
      result: null, // 結果（win / lose / draw）
    };
  }

  // 渡された状態の中身は使わず、常に初期値の新しい状態を返す。引数は書き換えない
  function resetPlayState(state) { // eslint-disable-line no-unused-vars
    return initialPlayState();
  }

  const api = { initialPlayState, resetPlayState, DEFAULT_MAX_REVISE };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Session = api;
})(typeof window !== "undefined" ? window : globalThis);
