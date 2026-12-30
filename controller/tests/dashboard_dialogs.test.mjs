// Nothing the browser can switch off may stand in front of an action.
//
//     node controller/tests/dashboard_dialogs.test.mjs
//
// `window.confirm` is SUPPRESSIBLE. After a page has put up one dialog the
// browser offers "prevent this page from creating additional dialogs", and
// from then on every confirm returns FALSE — which the calling code cannot
// tell apart from somebody pressing Cancel.
//
// Measured on a live install 2026-12-30: the emOS update button did nothing.
// The Echo was connected, 0.10.0-fx.1 against 0.11.1-fx.1 available, the
// button enabled and accent-coloured. No dialog, no log line, and no request
// — the controller's log for that window carries no `emos_update` POST at
// all. The click never left the browser, because `doEmosUpdate` opened with
// a `confirm()` and an `alert('Release check failed')` from the same page
// had already armed the suppression. One fault disabled the button for
// another, and the only visible symptom was a dead control (#456).
//
// Two halves, and the second is what makes the first stick:
//
//   - the asking happens in the page (`askConfirm` → `DialogHost`), so no
//     browser setting can refuse it;
//   - nothing calls `alert()` either, so nothing ARMS the suppression in the
//     first place. Fixing only the confirms would leave the next `alert` to
//     re-arm it for whatever native dialog a later change adds back.
//
// The one documented exception is `_ask`'s own fallback, for a caller that
// runs with no host mounted: there the native dialog is reached on purpose,
// because a promise nobody resolves is the hanging button this replaced.

import { readFileSync } from "fs";
import { fileURLToPath } from "url";
import { dirname, join } from "path";

const HERE = dirname(fileURLToPath(import.meta.url));
const JSX = join(HERE, "..", "static", "dashboard.jsx");
const src = readFileSync(JSX, "utf8");

// Same stripper as dashboard_definitions.test.mjs, and for its reason: the
// comments here QUOTE the rule they explain, so a guard that reads the raw
// file matches its own justification rather than the code obeying it.
const code = src
  .replace(/(^|[\s({,;=])\/\*[\s\S]*?\*\//g, "$1 ")
  .replace(/^[ \t]*\/\/.*$/gm, " ")
  .replace(/([^:])\/\/.*$/gm, "$1");

let failed = 0;
function check(name, ok, detail) {
  if (ok) return;
  failed++;
  console.error(`FAIL ${name}${detail ? `: ${detail}` : ""}`);
}

// `_ask`'s body is the only place allowed to reach a native dialog.
const askStart = code.indexOf("function _ask(");
check("_ask exists", askStart >= 0);
const askEnd = code.indexOf("\n}", askStart);
const fallback = code.slice(askStart, askEnd);

function sitesOutsideFallback(re) {
  const out = [];
  for (const m of code.matchAll(re)) {
    if (m.index >= askStart && m.index < askEnd) continue;
    out.push(code.slice(Math.max(0, m.index - 40), m.index + 30).replace(/\s+/g, " ").trim());
  }
  return out;
}

const natives = sitesOutsideFallback(/(^|[^.\w$])(?:window\.)?(?:confirm|alert)\s*\(/g);
check("no native dialog outside the fallback", natives.length === 0, natives.join(" | "));

check("the fallback is the documented one",
  /window\.confirm\(/.test(fallback) && /window\.alert\(/.test(fallback));

// A confirmation that is not awaited resolves to a Promise, which is always
// truthy — so `if (!askConfirm(...))` would run the action unconditionally.
// That is a worse failure than the one this file is about, and it is the
// mistake the rewrite could most easily have made at nine call sites.
const unawaited = [];
for (const m of code.matchAll(/askConfirm\s*\(/g)) {
  const before = code.slice(Math.max(0, m.index - 10), m.index);
  if (!/await\s*$/.test(before) && !/function\s*$/.test(before)) {
    unawaited.push(code.slice(Math.max(0, m.index - 50), m.index + 20).replace(/\s+/g, " ").trim());
  }
}
check("every askConfirm is awaited", unawaited.length === 0, unawaited.join(" | "));

check("the host exists", /function DialogHost\(\)/.test(code));
check("the host is rendered", /<DialogHost\s*\/>/.test(code));
// The irreversible paths are the ones this cost: name them, so a future
// rewrite that drops the ask from one of them fails here.
for (const fn of ["doEmosUpdate", "doRollback", "doEmosReflash"]) {
  const at = code.indexOf(`function ${fn}(`);
  check(`${fn} exists`, at >= 0);
  if (at < 0) continue;
  const body = code.slice(at, at + 1400);
  check(`${fn} asks before acting`, /await askConfirm\(/.test(body));
}

// ── and a failure the page cannot describe (#455) ──────────────────────
//
// `await r.json()` throws on a body that is not JSON — an ingress 502, a
// gateway timeout, an aiohttp 500 — and a SyntaxError carries no `error`
// field, so every handler fell through to its own fallback string. That is
// how a bare `Release check failed` reached a person while the controller's
// own answer named the cause. One reader, so no call site can reintroduce
// it; a status is always available, so the reason is never a guess.
// Scoped to the API object: a bare `fetch` elsewhere that reads its body
// only behind `if (r.ok)` has already decided it is not describing a
// failure, and the wizard has one. What must not come back is a method of
// API reading a body it cannot explain.
const apiStart = code.indexOf("const API = {");
const apiEnd = code.indexOf("\n};", apiStart);
check("the API object was found", apiStart >= 0 && apiEnd > apiStart);
const apiBlock = code.slice(apiStart, apiEnd);
const rawJson = [];
for (const m of apiBlock.matchAll(/await\s+r\.json\(\)/g)) {
  const near = apiBlock.slice(Math.max(0, m.index - 220), m.index);
  if (/let data = \{ code: 'error'/.test(near)) continue;   // blob(), already guarded
  rawJson.push(apiBlock.slice(Math.max(0, m.index - 60), m.index + 20).replace(/\s+/g, " ").trim());
}
check("API responses are read through one guarded reader", rawJson.length === 0,
      rawJson.join(" | "));
check("_apiBody always gives a reason", /code: 'bad_response'/.test(code));

if (failed) { console.error(`dashboard_dialogs: ${failed} failed`); process.exit(1); }
console.log("dashboard_dialogs: all ok");
