# 11/30 連打の点検（App Store の審査で戻された・しょーくんの iPad「チュートリアルで連打しまくったら進めなくなった」）
# usage: python3 tools/test/mash_check.py [秒=40] [回=3] [ipad|phone] [--mouse] [--aim]
# はじめての人（セーブなし）で、タイトルの「あそぶ」を連打 → ゲームの中をでたらめに速く何回もタップ（手持ち・盤面・ボタン・2本指）
# 0.25秒ごとに、止まっていないかを見る：
#  - busy（歩く・戦う）が12秒より長く続く
#  - 歩くとちゅう（phase walk）なのに busy でない
#  - ごほうびの番なのに、ごほうびの画面が出ていない
#  - 画面（シート）も冒険もない
#  - 浮いた積み木（ghost）が残る・ドラッグが残る
#  - JS のエラー
# 最後の ISSUES の下が空なら問題なし
import asyncio, sys, os, random, time
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = 'file://' + os.path.abspath(os.path.join(HERE, '../../games/path-quest/index.html'))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
SECS = float(args[0]) if args else 40
RUNS = int(args[1]) if len(args) > 1 else 3
DEV = args[2] if len(args) > 2 else 'ipad'
MOUSE = '--mouse' in sys.argv
AIM = '--aim' in sys.argv  # tap the finger, the right cells and the buttons on a sheet, too fast
VP = {'ipad': (820, 1180), 'phone': (390, 844)}[DEV]

STATE = """()=>{const r=PQ.run,vis=[...document.querySelectorAll('.sheet')].filter(s=>!s.hidden).map(s=>s.id);
 return {phase:r?r.phase:null,busy:PQ.busy,at:r?r.at:null,step:r?PQ.stepOf(PQ.rowOf(r.at)):0,intro:r?r.intro|0:0,sheets:vis,
  ghost:document.querySelectorAll('.ghost-tile').length,hp:r?r.hp:0,far:PQ.meta.far}}"""

async def one(b, seed, bad):
    rnd = random.Random(seed)
    ctx = await b.new_context(viewport={'width': VP[0], 'height': VP[1]}, has_touch=not MOUSE, is_mobile=not MOUSE, device_scale_factor=1)
    await ctx.add_init_script("if(!sessionStorage.getItem('m')){try{localStorage.clear()}catch(e){}sessionStorage.setItem('m',1)}")
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(FILE + '#fxtest'); await pg.wait_for_timeout(700)
    cdp = await ctx.new_cdp_session(pg) if not MOUSE else None

    async def tap(x, y):
        if MOUSE:
            await pg.mouse.click(x, y)
        else:
            await pg.touchscreen.tap(x, y)

    async def two(x1, y1, x2, y2):  # two fingers down together, then up
        if MOUSE: return
        tp = [{'x': x1, 'y': y1, 'id': 1}, {'x': x2, 'y': y2, 'id': 2}]
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': tp})
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    async def drag(x1, y1, x2, y2):
        if MOUSE:
            await pg.mouse.move(x1, y1); await pg.mouse.down(); await pg.mouse.move(x2, y2, steps=3); await pg.mouse.up(); return
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x1, 'y': y1, 'id': 3}]})
        for k in range(1, 4):
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x1 + (x2 - x1) * k / 3, 'y': y1 + (y2 - y1) * k / 3, 'id': 3}]})
        await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})

    async def boxes():
        return await pg.evaluate("""()=>{const R=e=>{if(!e)return null;const r=e.getBoundingClientRect();return r.width?[r.left,r.top,r.width,r.height]:null};
          return {slots:[...document.querySelectorAll('#hand .slot')].map(R).filter(Boolean),
                  cells:[...document.querySelectorAll('#board .cell')].map(R).filter(r=>r&&r[1]>0&&r[1]<innerHeight),
                  btns:[...document.querySelectorAll('.sheet:not([hidden]) button, #roll, #quit, .drawer button, .skill, #r-list > *')].map(R).filter(Boolean)}}""")

    # the title: mash あそぶ
    t = await pg.evaluate("()=>{const r=document.getElementById('t-new').getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]}")
    for _ in range(12):
        await tap(t[0] + rnd.uniform(-20, 20), t[1] + rnd.uniform(-8, 8)); await pg.wait_for_timeout(rnd.choice([0, 10, 25, 40]))

    t0 = time.time(); last = 0; busy_since = None; walk_free = None; reward_gap = None; none_gap = None; samples = 0; steps = set(); bx = await boxes()
    while time.time() - t0 < SECS:
        if time.time() - last > .25:
            last = time.time(); samples += 1
            s = await pg.evaluate(STATE); steps.add(s['step'])
            now = time.time()
            busy_since = (busy_since or now) if s['busy'] else None
            walk_free = (walk_free or now) if (s['phase'] == 'walk' and not s['busy']) else None
            reward_gap = (reward_gap or now) if (s['phase'] == 'reward' and 's-reward' not in s['sheets']) else None
            none_gap = (none_gap or now) if (not s['sheets'] and s['phase'] is None) else None
            for name, since, lim in [('busy too long', busy_since, 12), ('walk but not busy', walk_free, 2.5), ('reward without its sheet', reward_gap, 2.5), ('no sheet and no climb', none_gap, 2.5)]:
                if since and now - since > lim:
                    bad.append(f'seed {seed}: {name} {s}'); await ctx.close(); return
            if s['ghost'] and not s['busy'] and samples % 8 == 0:
                g2 = await pg.evaluate("()=>document.querySelectorAll('.ghost-tile').length")
                if g2: bad.append(f'seed {seed}: a floating block stays {s}')
            if 's-over' in s['sheets'] or 's-title' in s['sheets'] or 's-shop' in s['sheets']:
                # start again from the result / title / shop
                await pg.evaluate("()=>{const b=document.querySelector('#o-again:not([hidden]),#t-new,#sh-go');}")
            bx = await boxes()
        r = rnd.random()
        try:
            if AIM and r < .75:  # a player who taps the right things, but far too fast
                tg = await pg.evaluate("""()=>{const C=e=>{if(!e)return null;const b=e.getBoundingClientRect();return b.width?[b.left+b.width/2,b.top+b.height/2]:null};
                  const sh=[...document.querySelectorAll('.sheet')].find(s=>!s.hidden);
                  if(sh){const bs=[...sh.querySelectorAll('button:not([disabled]),#r-list > *')].filter(b=>b.offsetParent);return bs.length?bs.map(C).filter(Boolean):null}
                  const f=document.querySelector('.finger');const out=[];if(f)out.push(C(f.parentElement));
                  const r=PQ.run;if(r&&PQ.sel>=0){const F=PQ.frontier();for(const j of F.keys())if(PQ.fits(r.hand[PQ.sel],j,F))out.push(C(PQ.elOf(j)))}
                  return out.filter(Boolean)}""")
                if tg:
                    x, y = rnd.choice(tg); n = rnd.choice([1, 1, 2, 3])
                    for _ in range(n): await tap(x + rnd.uniform(-6, 6), y + rnd.uniform(-6, 6))
                    await pg.wait_for_timeout(rnd.choice([0, 0, 10, 30])); continue
            if r < .40 and bx['slots']:
                x, y, w, h = rnd.choice(bx['slots']); await tap(x + w * rnd.uniform(.2, .8), y + h * rnd.uniform(.2, .8))
            elif r < .72 and bx['cells']:
                x, y, w, h = rnd.choice(bx['cells']); await tap(x + w * rnd.uniform(.2, .8), y + h * rnd.uniform(.2, .8))
            elif r < .84 and bx['btns']:
                x, y, w, h = rnd.choice(bx['btns']); await tap(x + w / 2, y + h / 2)
            elif r < .90 and bx['slots'] and bx['cells']:
                a = rnd.choice(bx['slots']); c = rnd.choice(bx['cells'])
                await drag(a[0] + a[2] / 2, a[1] + a[3] / 2, c[0] + c[2] / 2, c[1] + c[3] / 2)
            elif r < .95 and bx['slots'] and bx['cells']:
                a = rnd.choice(bx['slots']); c = rnd.choice(bx['cells'])
                await two(a[0] + a[2] / 2, a[1] + a[3] / 2, c[0] + c[2] / 2, c[1] + c[3] / 2)
            else:
                await tap(rnd.uniform(5, VP[0] - 5), rnd.uniform(5, VP[1] - 5))
        except Exception as e:
            bad.append(f'seed {seed}: input error {str(e)[:80]}'); break
        await pg.wait_for_timeout(rnd.choice([0, 5, 15, 30, 60]))
    # after the mashing: can a calm player still go on? wait for the walk to end, then one right move with real taps
    for _ in range(60):
        s = await pg.evaluate(STATE)
        if not s['busy']: break
        await pg.wait_for_timeout(250)
    await pg.wait_for_timeout(900)
    s = await pg.evaluate(STATE)
    if s['phase'] == 'build' and not s['busy'] and not s['sheets']:
        ok = False
        for attempt in range(3):
            mv = await pg.evaluate("""()=>{const F=PQ.frontier(),r=PQ.run;for(let k=0;k<r.hand.length;k++)for(const j of F.keys())if(PQ.fits(r.hand[k],j,F)){
               const R=e=>{const b=e.getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2]};return {k,j,s:R(document.querySelectorAll('#hand .slot')[k]),c:R(PQ.elOf(j))}}
               return {roll:document.getElementById('roll').disabled?null:(b=>[b.left+b.width/2,b.top+b.height/2])(document.getElementById('roll').getBoundingClientRect())}}""")
            if 'k' not in mv:
                if mv.get('roll'): await tap(*mv['roll']); await pg.wait_for_timeout(1500); continue
                break
            at0 = s['at']
            if await pg.evaluate('()=>PQ.sel') != mv['k']: await tap(*mv['s']); await pg.wait_for_timeout(350)
            await tap(*mv['c']); await pg.wait_for_timeout(3000)
            s2 = await pg.evaluate(STATE)
            if s2['at'] != at0 or s2['phase'] != 'build' or s2['sheets']: ok = True; break
            # what is in the way?
            info = await pg.evaluate("""([x,y])=>{const e=document.elementFromPoint(x,y);return {top:e&&(e.id||e.className&&String(e.className.baseVal??e.className)),sel:PQ.sel}}""", mv['c'])
            bad.append(f'seed {seed}: a right move did not go (try {attempt}) {mv["k"]}->{mv["j"]} {info} {s2}')
        if not ok and not any(x.startswith(f'seed {seed}: a right move') for x in bad): bad.append(f'seed {seed}: no move found {s}')
    s = await pg.evaluate(STATE)
    print(f'seed {seed}: steps seen {sorted(steps)[:12]}… end {s}')
    if errs: bad.append(f'seed {seed}: errors {errs[:3]}')
    await ctx.close()

async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        await asyncio.gather(*[one(b, 100 + k, bad) for k in range(RUNS)])
        await b.close()
    print('ISSUES'); [print(' -', x) for x in bad]

asyncio.run(main())
