# 11/30 ぜんぶの画面の連打の点検（しょーくん「高速でいろんなボタンを連打しまくってデバッグ」）
# usage: python3 tools/test/mash_all.py [秒=90] [組=1]
#   1組 = 4つの画面を同時に：iPad たて（はじめての人）・iPad よこ（記録34段・スキル3つ・金貨たくさん）・スマホ（同じ）・マウス（はじめての人・アプリのまね）
# 見えていて押せる物（ボタン・手持ち・盤面・スキル・ごほうび・お店）から、でたらめに選んで超高速でタップ（同じ所を2〜6回・2本指・ドラッグ・長押し・
# たまに読みこみなおし・たまに画面のたて横を変える）
# 見ること（0.3秒ごと）：JS のエラー・unstick（とちゅうで止まった流れ＝あってはいけない）・busy が15秒より長い・画面なしで歩く/ごほうびのまま・
#   シートが2つ以上・浮いた積み木が残る・HP や金貨が数でない／マイナス／最大をこえる・手持ちが空・騎士くんのマスがない・騎士くんが盤面にいない
# 最後の ISSUES の下が空なら問題なし
import asyncio, sys, os, random, time, json
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = 'file://' + os.path.abspath(os.path.join(HERE, '../../games/path-quest/index.html'))
SECS = float(sys.argv[1]) if len(sys.argv) > 1 else 90
ROUNDS = int(sys.argv[2]) if len(sys.argv) > 2 else 1

PLAYER = {'bank': 5000, 'far': 34, 'seen': 1, 'up': {'hp': 3, 'atk': 2, 'roll': 2},
          'gear': {'own': ['w1', 's1', 'c1', 'w2'], 'eq': {'w': 'w1'}},
          'sk': {'own': ['turn', 'cross', 'clear', 'box', 'rain'], 'eq': ['turn', 'cross', 'clear']}}
APP = """window.APP_GAMECENTER=true;window.APP_SCORE=()=>0;window.APP_ACHIEVE=()=>0;window.APP_RANKING=()=>0;window.APP_ACHIEVEMENTS=()=>0;"""

CHECK = """()=>{const r=PQ.run,o=[];const vis=[...document.querySelectorAll('.sheet')].filter(s=>!s.hidden).map(s=>s.id);
 if(vis.length>1)o.push('two sheets '+vis);
 const m=PQ.meta;if(!Number.isFinite(m.bank)||m.bank<0)o.push('bank '+m.bank);
 if(r){for(const k of ['hp','maxHp','gold','rolls','atk','def'])if(!Number.isFinite(r[k]))o.push(k+' '+r[k]);
  if(r.hp>r.maxHp)o.push('hp>max '+r.hp+'/'+r.maxHp);if(r.gold<0)o.push('gold<0');if(r.rolls<0)o.push('rolls<0');
  if(!r.hand||!r.hand.length)o.push('no hand');else if(r.phase==='build'&&r.hand.some(t=>!t))o.push('a hole in the hand');
  if(!PQ.cellAtSafe(r.at))o.push('no cell under the knight');
  if(!vis.length&&!document.querySelector('#board .hero'))o.push('no knight on the board ('+r.phase+')')}
 return {phase:r?r.phase:null,busy:PQ.busy,vis,ghost:document.querySelectorAll('.ghost-tile').length,step:r?PQ.stepOf(PQ.rowOf(r.at)):-1,bad:o}}"""

AIM = """()=>{const C=e=>{if(!e)return null;const b=e.getBoundingClientRect();return b.width?[b.left+b.width/2,b.top+b.height/2]:null};
 const rw=document.getElementById('s-reward');if(!rw.hidden){const c=[...rw.querySelectorAll('.rrow')];return [C(c[Math.floor(Math.random()*c.length)]),C(document.getElementById('r-go'))].filter(Boolean)}
 const sh=[...document.querySelectorAll('.sheet')].find(s=>!s.hidden);if(sh){const g=sh.querySelector('#o-again,#t-new,#q-no,#sh-go');return g?[C(g)]:[]}
 const r=PQ.run;if(!r)return [];const F=PQ.frontier();const m=[];
 for(let k=0;k<r.hand.length;k++)for(const j of F.keys())if(PQ.fits(r.hand[k],j,F))m.push([k,j]);
 if(!m.length){const d=document.getElementById('roll');return d.disabled?[]:[C(d)]}
 const [k,j]=m[Math.floor(Math.random()*m.length)];return [C(document.querySelectorAll('#hand .slot')[k]),C(PQ.elOf(j))].filter(Boolean)}"""

TARGETS = """()=>{const out=[];const W=innerWidth,H=innerHeight;
 for(const e of document.querySelectorAll('button,#hand .slot,#board .cell,.skill,.rrow')){
  if(e.disabled)continue;const b=e.getBoundingClientRect();if(b.width<4||b.height<4)continue;
  const x=b.left+b.width/2,y=b.top+b.height/2;if(x<0||y<0||x>W||y>H)continue;
  const t=document.elementFromPoint(x,y);if(!t||!(t===e||e.contains(t)||t.contains(e)))continue;
  out.push([x,y,b.width,b.height,(e.id||e.className||e.tagName).toString().slice(0,24)])}
 return out}"""

async def one(b, name, seed, vp, touch, meta, app, issues, stats):
    rnd = random.Random(seed)
    ctx = await b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=touch, is_mobile=touch)
    seedjs = "if(!sessionStorage.getItem('z')){try{localStorage.clear();%s}catch(e){}sessionStorage.setItem('z',1)}" % (
        ("localStorage.setItem('pathquest.meta.v1',%s);" % json.dumps(json.dumps(meta))) if meta else '')
    await ctx.add_init_script(seedjs)
    if app: await ctx.add_init_script(APP)
    pg = await ctx.new_page(); errs = []; warns = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
    pg.on('console', lambda m: (warns.append(m.text[:80]) if m.type == 'warning' and m.text.startswith('unstick') else
                                errs.append('console: ' + m.text[:160]) if m.type == 'error' and 'ERR_' not in m.text and 'Failed to load resource' not in m.text else None))
    await pg.goto(FILE + '#fxtest'); await pg.wait_for_timeout(600)
    cdp = await ctx.new_cdp_session(pg) if touch else None
    taps = 0; steps = set(); screens = set(); hit = {}

    async def tap(x, y):
        nonlocal taps; taps += 1
        if touch: await pg.touchscreen.tap(x, y)
        else: await pg.mouse.click(x, y)

    async def press(x, y, ms):
        if touch:
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y, 'id': 7}]})
            await pg.wait_for_timeout(ms)
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        else:
            await pg.mouse.move(x, y); await pg.mouse.down(); await pg.wait_for_timeout(ms); await pg.mouse.up()

    async def two(a, c):
        if not touch: return
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': a[0], 'y': a[1], 'id': 1}, {'x': c[0], 'y': c[1], 'id': 2}]})
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    async def drag(a, c):
        if not touch:
            await pg.mouse.move(a[0], a[1]); await pg.mouse.down(); await pg.mouse.move(c[0], c[1], steps=4); await pg.mouse.up(); return
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': a[0], 'y': a[1], 'id': 3}]})
        for k in range(1, 5):
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': a[0] + (c[0] - a[0]) * k / 4, 'y': a[1] + (c[1] - a[1]) * k / 4, 'id': 3}]})
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    last_jump = time.time()
    t0 = time.time(); last = 0; tg = []; busy_since = None; lost_since = None; reported = set()
    def report(msg):
        if msg not in reported:
            reported.add(msg); issues.append(f'{name}: {msg}')
    while time.time() - t0 < SECS:
        if time.time() - last > .3:
            last = time.time()
            try:
                s = await pg.evaluate(CHECK)
            except Exception as e:
                report(f'check failed {str(e)[:80]}'); break
            steps.add(s['step']); screens.update(s['vis'] or ['game' if s['phase'] else 'none'])
            for x in s['bad']: report(x)
            now = time.time()
            busy_since = (busy_since or now) if s['busy'] else None
            lost = (not s['vis']) and (s['phase'] in (None, 'walk', 'reward') and not s['busy'])
            lost_since = (lost_since or now) if lost else None
            if busy_since and now - busy_since > 15: report(f'busy for 15s {s}'); busy_since = None
            if lost_since and now - lost_since > 4: report(f'nothing on screen {s}'); lost_since = None
            if s['ghost'] > 1: report('two floating blocks')
            tg = await pg.evaluate(TARGETS)
        if not tg:
            await pg.wait_for_timeout(30); continue
        r = rnd.random()
        try:
            if time.time() - last_jump > 14:  # now and then, close to a reward, a captain or the king, so those screens get mashed too
                last_jump = time.time()
                await pg.evaluate("(st)=>{const r=PQ.run;if(r&&r.phase==='build'&&!PQ.busy&&![...document.querySelectorAll('.sheet')].some(s=>!s.hidden)&&st>PQ.stepOf(PQ.rowOf(r.at))+1){PQ.jump(st);r.hp=r.maxHp=Math.max(r.maxHp,60);r.atk=Math.max(r.atk,12);PQ.render()}}", rnd.choice([8, 9, 18, 19, 28, 38, 48, 49, 58, 98, 99]))
                continue
            if r < .36:  # the right thing, far too fast: a block that fits and its place, a reward card and its sign
                mv = await pg.evaluate(AIM)
                for _ in range(rnd.choice([1, 2, 3])):
                    for x, y in mv:
                        await tap(x + rnd.uniform(-5, 5), y + rnd.uniform(-5, 5)); await pg.wait_for_timeout(rnd.choice([0, 10, 30]))
            elif r < .76:
                t = rnd.choice(tg); hit[t[4]] = hit.get(t[4], 0) + 1
                for _ in range(rnd.choice([1, 1, 2, 2, 3, 4, 6])):
                    await tap(t[0] + rnd.uniform(-t[2] / 3, t[2] / 3), t[1] + rnd.uniform(-t[3] / 3, t[3] / 3))
                    await pg.wait_for_timeout(rnd.choice([0, 0, 8, 20]))
            elif r < .84:
                a, c = rnd.choice(tg), rnd.choice(tg); await drag(a, c)
            elif r < .91:
                a, c = rnd.choice(tg), rnd.choice(tg); await two(a, c)
            elif r < .95:
                t = rnd.choice(tg); await press(t[0], t[1], rnd.choice([300, 700, 900]))
            elif r < .975:
                await tap(rnd.uniform(2, vp[0] - 2), rnd.uniform(2, vp[1] - 2))
            elif r < .99:  # the screen turns (iPad / phone on its side) and back
                await pg.set_viewport_size({'width': vp[1], 'height': vp[0]}); await pg.wait_for_timeout(rnd.choice([60, 400]))
                await pg.set_viewport_size({'width': vp[0], 'height': vp[1]})
            else:  # the app is closed and opened again (maybe in the middle of a walk)
                await pg.reload(); await pg.wait_for_timeout(500)
        except Exception as e:
            report(f'input error {str(e)[:80]}')
        await pg.wait_for_timeout(rnd.choice([0, 0, 5, 15, 40]))
    for e in errs: report('error ' + e)
    if warns: report(f'unstick x{len(warns)} {warns[:3]}')
    stats.append(f'{name}: taps {taps} · steps {sorted(steps)[-1] if steps else 0} max · screens {sorted(screens)} · most hit {sorted(hit.items(), key=lambda x: -x[1])[:5]}')
    await ctx.close()

async def main():
    issues, stats = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for k in range(ROUNDS):
            s = 1000 + 10 * k
            await asyncio.gather(
                one(b, f'iPad-tate-new#{k}', s, (820, 1180), True, None, False, issues, stats),
                one(b, f'iPad-yoko-player#{k}', s + 1, (1180, 820), True, PLAYER, True, issues, stats),
                one(b, f'phone-player#{k}', s + 2, (390, 844), True, PLAYER, False, issues, stats),
                one(b, f'mouse-new-app#{k}', s + 3, (820, 1180), False, None, True, issues, stats))
        await b.close()
    for x in stats: print(x)
    print('ISSUES'); [print(' -', x) for x in issues]

asyncio.run(main())
