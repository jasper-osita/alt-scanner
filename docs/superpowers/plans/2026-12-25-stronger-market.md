# Stronger Market plan

**Spec:** `docs/superpowers/specs/2026-12-25-stronger-market-design.md`

1. Core (pure, `<script id="core">`), test `tests/strong_test.mjs`: `SM_GROUPS`, `smPrep(K)`, `smAt(S, key, b)`, `smDir(F)`, `smRank(F, d)`, `smReplay(SS, b, dir, d, beforeKey)`, `smBin(now)`, `smLiveK(K, price, now)`.
   Tests: scaling by the normal day, no look-ahead, a planted edge is found, random walks give none, closed and short history.
2. Page `macrostr` "Stronger Market" (UI script, after Pair Picker): `SM`, `smLoad`, `smCalc`, `smCardHTML`, `renderSM`; nav, + menu, phone Boards. Test `t_strong`.
3. CLAUDE.md, version bump, `t_pair t_tabs t_phone t_smoke`.
