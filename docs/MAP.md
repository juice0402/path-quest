# PATH QUEST の地図

直す前にここを見る → grep -n で場所をさがす → その前後だけ読む → 変わる所だけ Edit → ビルド → テスト。

## 出口とビルド
- 遊ぶ人が開くのは **games/path-quest/index.html**（1ファイルで動く・場所も名前もこのまま。工房の取りこみ・App Store・試遊リンクはこれを使う）。**自動で作るファイル・手で直さない・読まない**（2行目に見出しの印）
- 直すのは **games/path-quest/src/page.html**（コード・CSS・HTML。約440KB）と **games/path-quest/assets/**（絵 208こ・webp）
- 作る：`node tools/build/build.mjs`（Node の標準だけ。page.html の `{{asset:名前}}` に assets/名前 を base64 で埋めて index.html を書く）
- ずれていないか見る：`node tools/build/build.mjs --check`（ちがえば 1 で終わる）
- 絵を足す・かえる：assets/ にファイルを置き、page.html に `{{asset:ファイル名}}`（例 `<image href="{{asset:a-hero.webp}}">`・`url("{{asset:ui-plank.webp}}")`）。page.html に base64 を書いてしまったら `node tools/build/extract.mjs` で assets/ に出す
- 名前のきまり：`a-◯`＝`<symbol id="a-◯">` の絵（騎士くん・敵・装備・物）、`ui-◯`・`t-◯`＝CSS の `--ui-◯`・`--t-◯`、`cr-◯`・`cr_w-◯`＝景色の生き物（const CR・CR_W）
- セーブのキー：`pathquest.meta.v1`・`pathquest.run.v3`（page.html 1454行。変えない）
- レビューのお願い（12/7 ios-kobo#69）：遊んだ回数 `pathquest.runs.v1`（gameOver で1つふやす・スクショの場面では数えない）が3以上で自己ベストのとき、結果の画面が出て2.4秒後に `askReview()`（Game Center のところ。`window.APP_REVIEW` があるときだけ）。点検は `python3 tools/test/review_check.py`

## ファイル
| ところ | 役目 |
|---|---|
| games/path-quest/src/page.html | ゲームの本体（下の見出し） |
| games/path-quest/assets/ | 絵のファイル（読まない。見るときは Read で画像として） |
| games/path-quest/index.html | ビルドで作る出口（読まない・手で直さない） |
| games/path-quest/RELEASES.md | 版を出す合図（工房のお知らせに出る） |
| tools/build/ | build.mjs（作る・--check）・extract.mjs（埋めこみの絵を assets/ に出す） |
| tools/test/ | テスト（index.html を開く → 直したら先に build） |
| tools/ui/tweak_*.py | その日の直しの記録（1回だけ当てたもの。もう走らせない） |
| tools/audio/ | 音：sound.js を直して `python3 tools/audio/build_sound.py`（page.html の /*SND:begin*/〜/*SND:end*/ に入る）→ build |
| tools/ui/prune_css.py・dedupe_css.py | 使っていない CSS をけずる（page.html に当てる）→ build |
| tools/art/・tools/build_art.py・tools/ui/build_ui_1104.py・build_stamp_1104.py | 古い絵の道具（base64 を index.html に直接入れる）。使うときは build → 道具 → `node tools/build/extract.mjs games/path-quest/index.html` → build |
| tools/release/ | main への push で RELEASES.md の版にタグを付ける（.github/workflows/release.yml） |

## src/page.html の見出し（行の目安）
- 1〜12 head・13〜1326 CSS
  - 386 画面の作り・499 木と紙の見た目・525〜1079 fx の CSS（A 板・B 動き・C 生きもの・D 立ち上がる物）
  - 778 お店・946 下の棚（スキル・サイコロ・手持ち）・1015 ごほうび・1089 結果の画面・1120 特別な積み木・1256 Canva の UI・1323 スタンプ
- 1330〜1333 絵の置き場（CSS の変数と `<svg class="art-defs">` の symbol。中身はほぼ `{{asset:…}}`）・1334〜1449 画面の HTML
- 1450〜4833 script
  - 1454 セーブのキー・1462 盤面の形・1477 FXH（効果のフック）・1488 景色（20段ごと）・1540 スプライト・1569 BLOCKS（積み木の色）
  - 1632 Canva の絵を描く関数（U・FA・blockSVG・roadSVG・tileArt0・LOOT・LX）・1723 敵（1724 FOES・1744 QK くせ）
  - 1853 装備（1858 GEAR）・1952 スキル（1954 SKILLS）・1990 meta（2005 UPS 強化・2035 LOCK 段で出てくる）・2054 冒険の状態
  - 2121 道のつながり・2163 描く（render・patchKids・setH・offPause）・2423 効果・2530 動き（置く・歩く・戦い）
  - 2766 冒険中のスキル・2998 立っている敵・3056 魔法と毒・3094 おもちゃ箱（3119 TOY）・3182 おもちゃの武器・3258 ごほうび
  - 3361 冒険の終わり・3426 紙・3438 お店（shopAct・detailHTML）・3610 タップとドラッグ・3693 ボタン
  - 3653 止まらないしくみ（11/30・unstick・見張り・連打よけ。下の「連打」）
  - 3768〜4100 音（自動で入る：sound.js から。ここは手で直さない）
  - 4172 Game Center（実績とさいこう記録・タイトルのボタン。下の「アプリ」）
  - 4204 テスト用（#fxtest で window.PQ）・4209 App Store のスクショの場面（navigator.webdriver のときだけ。`location.hash='shot=title|climb|foe|reward|boss|shop'`。道は lay() で並べる。たしかめ tools/test/shot_store.py）
  - 4164 fx A 板・4275 fx B 動き・4524 fx C 生きもの（4536 CR 景色の生き物）

## アプリ（App Store）
- アイコン：docs/kobo/icon.png（1024px・透明なし。Canva の AI＝A。tools/ART.md）
- スクショの場面は上の #shot=。アプリの設定（ios-kobo の apps/path/）は【ios】のチャットが作る
- Game Center（11/26）：ランキング path_best（さいこう記録＝meta.far 段）と実績14こ。決まりは docs/kobo/gamecenter.json（id は変えない・使い回さない）
  - page.html：saveMeta のたびに gcMeta（記録・スキル・装備の実績）・takeReward（おもちゃLv5・大進化）・gameOver（金貨200枚・APP_SCORE）・「Game Center」の節（取った実績は pathquest.ach.v1。開いたときと app-gamecenter で全部を送りなおす。#shot= のときは取らない）
  - タイトルの「ランキング」「実績」の緑の板は APP_GAMECENTER===true のときだけ（ウェブでは出ない）
  - バッジ：`python3 tools/art/make_badges.py [見本.png]` → docs/kobo/achievements/<id>.png（絵と地面は tools/art/badge_src/・tools/ART.md）
  - たしかめ：`python3 tools/test/gc_check.py [out.png]`（ウェブ・アプリ・冒険の中・スクショの場面）
- 連打（11/30・App Store の審査で iPad が止まった・しょーくんの iPad「チュートリアルで連打したら進めなくなった」）
  - 歩く・戦うのとちゅうでエラーが起きると busy のまま全部止まっていた → proceed は try/catch で unstick（歩きをもう1回だけやり直す → だめなら積み木を置く番にもどす・ごほうびの画面を出しなおす）
  - 見張り（0.7秒ごと）：busy なのに待っているタイマー（sleep・SLEEPS）が0、または画面なしで walk・reward のまま、が約2秒 → unstick（スクショの場面では動かない）
  - 連打のひとつながり（tapRun）：同じ所（48px）を続けて押すと1つの連打。from＝0.25秒より短い間（積み木に使う）・loose＝0.45秒より短い間（シートと盤面に使う）の始まりの時と、シートの上で始まったかを持つ
    - 出たばかりの結果・帰還・ごほうびのシートは0.25秒タップを受けない。シートが出る前から続いている連打は、1秒まで受けない（テストでシートのボタンを押すときは0.3秒待つ）
    - シートの上で始まった連打は、シートが閉じたあと1秒まで盤面に入らない
    - 積み木を選んだ連打では、1秒まで選んだのを放さない（間をあけたタップで放す）
  - サイコロは0.35秒に1回・画面を変えるボタン（あそぶ・もう一回 など）は0.45秒のうちの2回目を受けない・resume は歩いている間は何もしない・useSkill と skbar は busy のあいだ受けない
  - たしかめ：`python3 tools/test/stuck_check.py`（とちゅうのエラー・なくなった画面・連打）・`python3 tools/test/mash_check.py [秒] [回] [ipad|phone] [--aim] [--mouse]`（でたらめ・速すぎるタップ）・`python3 tools/test/mash_all.py [秒] [組]`（全部の画面のボタン・iPad たて/よこ・スマホ・マウス・読みこみなおし・向きの変更。unstick が出たら問題）・`python3 tools/test/tut_mash.py [回] [seed]`（データなし → はじめての案内を連打。iPad たて 631×908・よこ 1180×820・スマホ。指のさす所が画面の中でいちばん上か・帰還・つづける・もう一回・読みこみなおしのあとも進めるか）
  - ui_run.py specials はもとから、よく落ちる（前の冒険が残って PQ.jump が後ろへとぶ。11/30 前の main でも同じ）。flow と ui_robust.py の reload も、たまに行き止まり・倒れることで落ちる（もう一度）

## 試遊リンク（claude.ai のアーティファクト）
- いつもの：index.html を publish。はじめて用：index.html の最初の `<script>` の直後に記録とセーブを消す1行・`<title>` を「PATH QUEST はじめて用」にしたコピー（作り方は引き継ぎ claude/path-handoff.md）

## つぎの分割（code-rules の B）
- ② コードを src/ に分ける（1ファイル500行くらいまで・データは src/data/）。build.mjs がまとめる
- ③ この地図を分けたファイルに合わせる
- ④ CI でビルドのずれを見る（build.mjs --check）
