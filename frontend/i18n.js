// 表示言語の決定・文言カタログの検証・文言の差し込みを行う純粋ロジック。DOM には触れない。
// ブラウザでは window.I18n、Node では module.exports で公開する。
(function (root) {
  "use strict";

  const LOCALES = ["ja", "en"];
  const DEFAULT_LOCALE = "ja";

  // ja は現行の画面文言と同一。en は同じキー集合・同じ {name} プレースホルダー名にする。
  const CATALOG = {
    ja: {
      // ---- 共通・言語切り替え ----
      "doc.title": "バトエン復活",
      "lang.switcher.label": "言語",
      "lang.ja": "日本語",
      "lang.en": "English",

      // ---- S-01 タイトル ----
      "title.heading": "バトエン復活",
      "title.headingMain": "バトエン",
      "title.headingAccent": "復活",
      "title.lead": "テーマを入れると、AIがえんぴつとキャラクターを作ります。",
      "title.start": "はじめる",

      // ---- S-02 テーマ入力 ----
      "theme.heading": "テーマを入力",
      "theme.hint": "例：校長先生 ／ 炎を操る猫 ／ AWSアーキテクト",
      "theme.placeholder": "テーマを入力",
      "theme.generate": "生成する",
      "theme.back": "もどる",

      // ---- S-03 確認・改造 ----
      "confirm.autoArt": "生成・改造のたびにイラストも自動で作る（1枚 約$0.04）",
      "confirm.imageRegenerate": "イラストを再生成",
      "confirm.pencilLength.label": "鉛筆の長さ",
      "confirm.pencilLength.remaining": "残り{count}回",
      "confirm.revise.placeholder": "例：もっと強そうにして",
      "confirm.revise.button": "改造する",
      "confirm.redo": "作り直す",
      "confirm.startBattle": "この内容で対戦",
      "confirm.art.generating": "イラストを生成中…（数秒かかります）",
      "confirm.art.failed": "イラストを生成できませんでした。「イラストを再生成」で再試行できます",

      // ---- 技種別・面ラベル ----
      "face.type.attack": "攻撃",
      "face.type.heal": "回復",
      "face.type.miss": "ミス",
      "face.type.boost": "強化",
      "face.label.withPower": "{type}（{power}）",
      "face.label.noPower": "{type}",

      // ---- 改造差分 ----
      "revise.diff.changedTag": "改",
      "revise.diff.nameChange": "{before} → {after}",
      "revise.diff.typeChange": "{before} → {after}",
      "revise.diff.up": "▲{delta}",
      "revise.diff.down": "▼{delta}",
      "revise.diff.deltaSeparator": "　",
      "revise.diff.textChanged": "説明を変更",
      "revise.diff.separator": " ／ ",

      // ---- S-04 対戦 ----
      "battle.fighter.player": "あなた",
      "battle.fighter.cpu": "CPU",
      "battle.hp": "HP",
      "battle.boost.label": "⚡ BOOST",
      "battle.turn.label": "TURN",
      "battle.turn.max": "/ 20",
      "battle.vs": "VS",
      "battle.turnBanner.player": "あなたのターン！",
      "battle.turnBanner.cpu": "CPUのターン",
      "battle.cmd.roll": "🎲 鉛筆を転がす",
      "battle.cmd.healPotion": "💊 回復薬",
      "battle.cmd.powerStone": "💎 パワーストーン",
      "battle.cmd.swap": "🔁 鉛筆を交換",
      "battle.cmd.surrender": "🏳 降参する",
      "battle.itemCount": "×{count}",
      "battle.boostFloat": "強化！",
      "battle.miss": "MISS",

      // ---- スキルポップアップ ----
      "popup.actor.player": "あなた",
      "popup.actor.cpu": "CPU",
      "popup.face": "面{n}",
      "popup.unknown": "不明",
      "popup.effect.attack": "{n}ダメージ",
      "popup.effect.heal": "HP{n}回復",
      "popup.effect.boost": "次の攻撃を強化",
      "popup.effect.miss": "何も起こらない",

      // ---- S-05 結果 ----
      "result.win": "勝ち！",
      "result.lose": "負け…",
      "result.draw": "引き分け",
      "result.detail": "あなた HP {playerHp} ／ CPU HP {cpuHp}（{turns}ターン）",
      "result.again": "もう一度",
      "result.toTitle": "タイトルへ",

      // ---- ローディング・トースト・エラー ----
      "loading.message": "鉛筆を削っています…",
      "toast.themeRequired": "テーマを入力してください",
      "toast.reviseRequired": "改造の指示を入力してください",
      "toast.noChange": "技に変化はありませんでした（AIが元のまま返しました）",
      "error.network": "通信に失敗しました（{status}）",
      "error.effectTimeout": "演出がタイムアウトしました",

      // ---- aria-label ----
      "aria.languageSwitcher": "言語の切り替え",
      "aria.themeInput": "テーマ",
      "aria.reviseInput": "改造の指示",
      "aria.pencilLength": "鉛筆の長さ",
      "aria.playerHp": "あなたのHP",
      "aria.cpuHp": "CPUのHP",
      "aria.battleLog": "対戦ログ",
      "aria.commands": "コマンド",
    },
    en: {
      // ---- 共通・言語切り替え ----
      "doc.title": "Re-BATEN",
      "lang.switcher.label": "Language",
      "lang.ja": "日本語",
      "lang.en": "English",

      // ---- S-01 タイトル ----
      "title.heading": "Re-BATEN",
      "title.headingMain": "Re-",
      "title.headingAccent": "BATEN",
      "title.lead": "Enter a theme and AI will create a pencil and a character for you.",
      "title.start": "Start",

      // ---- S-02 テーマ入力 ----
      "theme.heading": "Enter a theme",
      "theme.hint": "e.g. A school principal / A cat that controls fire / An AWS architect",
      "theme.placeholder": "Enter a theme",
      "theme.generate": "Generate",
      "theme.back": "Back",

      // ---- S-03 確認・改造 ----
      "confirm.autoArt": "Automatically create an illustration on each generation or revision (about $0.04 each)",
      "confirm.imageRegenerate": "Regenerate illustration",
      "confirm.pencilLength.label": "Pencil length",
      "confirm.pencilLength.remaining": "{count} left",
      "confirm.revise.placeholder": "e.g. Make it look stronger",
      "confirm.revise.button": "Revise",
      "confirm.redo": "Start over",
      "confirm.startBattle": "Battle with this",
      "confirm.art.generating": "Generating illustration… (takes a few seconds)",
      "confirm.art.failed": "Could not generate the illustration. Press \"Regenerate illustration\" to retry.",

      // ---- 技種別・面ラベル ----
      "face.type.attack": "Attack",
      "face.type.heal": "Heal",
      "face.type.miss": "Miss",
      "face.type.boost": "Boost",
      "face.label.withPower": "{type} ({power})",
      "face.label.noPower": "{type}",

      // ---- 改造差分 ----
      "revise.diff.changedTag": "Rev",
      "revise.diff.nameChange": "{before} → {after}",
      "revise.diff.typeChange": "{before} → {after}",
      "revise.diff.up": "▲{delta}",
      "revise.diff.down": "▼{delta}",
      "revise.diff.deltaSeparator": " ",
      "revise.diff.textChanged": "Description changed",
      "revise.diff.separator": " / ",

      // ---- S-04 対戦 ----
      "battle.fighter.player": "You",
      "battle.fighter.cpu": "CPU",
      "battle.hp": "HP",
      "battle.boost.label": "⚡ BOOST",
      "battle.turn.label": "TURN",
      "battle.turn.max": "/ 20",
      "battle.vs": "VS",
      "battle.turnBanner.player": "Your turn!",
      "battle.turnBanner.cpu": "CPU's turn",
      "battle.cmd.roll": "🎲 Roll the pencil",
      "battle.cmd.healPotion": "💊 Heal Potion",
      "battle.cmd.powerStone": "💎 Power Stone",
      "battle.cmd.swap": "🔁 Swap pencil",
      "battle.cmd.surrender": "🏳 Surrender",
      "battle.itemCount": "×{count}",
      "battle.boostFloat": "Boost!",
      "battle.miss": "MISS",

      // ---- スキルポップアップ ----
      "popup.actor.player": "You",
      "popup.actor.cpu": "CPU",
      "popup.face": "Face {n}",
      "popup.unknown": "Unknown",
      "popup.effect.attack": "{n} damage",
      "popup.effect.heal": "Heals {n} HP",
      "popup.effect.boost": "Boosts the next attack",
      "popup.effect.miss": "Nothing happens",

      // ---- S-05 結果 ----
      "result.win": "You win!",
      "result.lose": "You lose…",
      "result.draw": "Draw",
      "result.detail": "You: HP {playerHp} / CPU: HP {cpuHp} ({turns} turns)",
      "result.again": "Play again",
      "result.toTitle": "Back to title",

      // ---- ローディング・トースト・エラー ----
      "loading.message": "Sharpening the pencil…",
      "toast.themeRequired": "Please enter a theme",
      "toast.reviseRequired": "Please enter a revision instruction",
      "toast.noChange": "No faces changed (the AI returned the original)",
      "error.network": "Request failed ({status})",
      "error.effectTimeout": "The animation timed out",

      // ---- aria-label ----
      "aria.languageSwitcher": "Switch language",
      "aria.themeInput": "Theme",
      "aria.reviseInput": "Revision instruction",
      "aria.pencilLength": "Pencil length",
      "aria.playerHp": "Your HP",
      "aria.cpuHp": "CPU HP",
      "aria.battleLog": "Battle log",
      "aria.commands": "Commands",
    },
  };

  const PLACEHOLDER_RE = /\{(\w+)\}/g;

  /** "ja" / "en" はそのまま返し、それ以外は null を返す。 */
  function normalizeLocale(value) {
    return value === "ja" || value === "en" ? value : null;
  }

  /**
   * 起動時の Locale を決める。
   * 保存値が有効ならそれ、無ければブラウザ優先言語の先頭が en 系なら en、他は ja。
   * @param {{storedLocale?: unknown, navigatorLanguages?: unknown}} [input]
   */
  function resolveInitialLocale(input) {
    const { storedLocale, navigatorLanguages } = input || {};
    const stored = normalizeLocale(storedLocale);
    if (stored) return stored;
    const first = Array.isArray(navigatorLanguages)
      ? navigatorLanguages[0]
      : navigatorLanguages;
    if (typeof first === "string" && first.toLowerCase().startsWith("en")) return "en";
    return DEFAULT_LOCALE;
  }

  function placeholdersOf(template) {
    const names = new Set();
    String(template).replace(PLACEHOLDER_RE, (_, name) => {
      names.add(name);
      return "";
    });
    return names;
  }

  const sameSet = (a, b) => a.size === b.size && [...a].every((x) => b.has(x));

  /**
   * ja と en のキー集合・プレースホルダー名集合の一致を検証する。
   * @returns {{ok: boolean, missingKeys: string[], placeholderMismatches: string[]}}
   */
  function validateCatalog(catalog) {
    const ja = (catalog && catalog.ja) || {};
    const en = (catalog && catalog.en) || {};
    const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
    const allKeys = [...new Set([...Object.keys(ja), ...Object.keys(en)])];
    const missingKeys = allKeys.filter((k) => !has(ja, k) || !has(en, k));
    const placeholderMismatches = allKeys.filter(
      (k) => has(ja, k) && has(en, k) && !sameSet(placeholdersOf(ja[k]), placeholdersOf(en[k])),
    );
    return {
      ok: missingKeys.length === 0 && placeholderMismatches.length === 0,
      missingKeys,
      placeholderMismatches,
    };
  }

  /** テンプレート中の {name} を params の値で置き換える。params に無い名前はそのまま残す。 */
  function interpolate(template, params) {
    const p = params || {};
    return String(template).replace(PLACEHOLDER_RE, (whole, name) =>
      Object.prototype.hasOwnProperty.call(p, name) ? String(p[name]) : whole,
    );
  }

  /**
   * 文言を取得する。現在 Locale に無ければ ja にフォールバックし、キーを console.warn に記録する。
   * ja にも無ければキー名を返す。
   */
  function t(locale, key, params) {
    const own = (o, k) => o && Object.prototype.hasOwnProperty.call(o, k);
    const loc = normalizeLocale(locale) || DEFAULT_LOCALE;
    if (own(CATALOG[loc], key)) return interpolate(CATALOG[loc][key], params);
    if (typeof console !== "undefined" && console.warn) {
      console.warn(`[i18n] missing key: ${key} (locale: ${loc})`);
    }
    if (own(CATALOG[DEFAULT_LOCALE], key)) return interpolate(CATALOG[DEFAULT_LOCALE][key], params);
    return key;
  }

  /** 数値などのプレースホルダーを差し込んだ文言を返す。 */
  function format(locale, key, params) {
    return t(locale, key, params);
  }

  /** Language_Switcher を表示するか。タイトル画面かつ Loading_Overlay 非表示のときだけ true。 */
  function isSwitcherVisible(state) {
    const { activeScreen, loading } = state || {};
    return activeScreen === "screen-title" && loading === false;
  }

  const api = {
    LOCALES,
    isSwitcherVisible,
    CATALOG,
    normalizeLocale,
    resolveInitialLocale,
    validateCatalog,
    interpolate,
    t,
    format,
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.I18n = api;
})(typeof window !== "undefined" ? window : globalThis);
