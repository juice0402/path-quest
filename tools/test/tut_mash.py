# 11/30 はじめての案内（指と矢じるし）の連打の点検（【shoot】の審査で戻された形を PATH QUEST でも）
# usage: python3 tools/test/tut_mash.py [回=6]
# iPad たて（アプリの拡大のあと 631×908）・よこ（1180×820）・スマホ（390×844）で、データなし → あそぶ を連打 →
#  - 指がさす物（手持ちの積み木 → 上のマス）が画面の中にあって、いちばん上にある（ほかの物の下でない）か
#  - 指の所を連打（2〜6回・すき間0〜30ms）→ 上のマスを連打 で、騎士くんが進むか（記録2段まで案内が続く）
#  - 案内のとちゅうで 帰還 → つづける・帰還する → もう一回・読みこみなおし → あそぶ（つづき）をしても、指が出て進めるか
# 最後の ISSUES の下が空なら問題なし
import asyncio, sys, os, random
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = 'file://' + os.path.abspath(os.path.join(HERE, '../../games/path-quest/index.html'))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 6
ONLY = sys.argv[2] if len(sys.argv) > 2 else ''  # e.g. 202: just that seed
SIZES = {'ipad-tate(631x908)': (631, 908), 'ipad-yoko(1180x820)': (1180, 820), 'phone(390x844)': (390, 844)}

FINGER = """()=>{const f=document.querySelector('.finger');if(!f)return null;const t=f.parentElement,b=t.getBoundingClientRect();
 const x=b.left+b.width/2,y=b.top+b.height/2,top=document.elementFromPoint(x,y);
 return {x,y,kind:t.classList.contains('slot')?'slot':t.classList.contains('cell')?'cell':t.id||t.className,
   inside:x>0&&y>0&&x<innerWidth&&y<innerHeight&&b.width>8,reach:!!top&&(top===t||t.contains(top)||(t.classList.contains('cell')&&document.getElementById('view').contains(top))),
   over:top&&!(top===t||t.contains(top))?(top.id||String(top.className&&top.className.baseVal!==undefined?top.className.baseVal:top.className)).slice(0,40)+' in '+((top.closest('[id]')||{}).id||''):''}}"""
ST = "()=>({at:PQ.run&&PQ.run.at,far:PQ.meta.far,intro:PQ.run?PQ.run.intro|0:-1,busy:PQ.busy,phase:PQ.run&&PQ.run.phase,sheets:[...document.querySelectorAll('.sheet')].filter(s=>!s.hidden).map(s=>s.id)})"

async def one(b, label, vp, seed, bad):
    rnd = random.Random(seed)
    ctx = await b.new_context(viewport={'width': vp[0], 'height': vp[1]}, has_touch=True, is_mobile=True)
    await ctx.add_init_script("if(!sessionStorage.getItem('t')){try{localStorage.clear()}catch(e){}sessionStorage.setItem('t',1)}")
    pg = await ctx.new_page(); errs = []; warns = []
    pg.on('pageerror', lambda e: errs.append(str(e)[:120]))
    pg.on('console', lambda m: warns.append(m.text[:60]) if m.type == 'warning' and m.text.startswith('unstick') else None)
    await pg.goto(FILE + '#fxtest'); await pg.wait_for_timeout(600)
    tag = f'{label} #{seed}'; trail = []; gaps = []

    async def mash(x, y, n):
        for _ in range(n):
            await pg.touchscreen.tap(x + rnd.uniform(-8, 8), y + rnd.uniform(-8, 8)); await pg.wait_for_timeout(rnd.choice([0, 0, 10, 30]))

    async def start_button(sel):
        p = await pg.evaluate(f"()=>{{const e=document.querySelector('{sel}');if(!e||e.offsetParent===null)return null;const b=e.getBoundingClientRect();return [b.left+b.width/2,b.top+b.height/2]}}")
        return p

    async def guided_steps(want, why):  # follow the finger, mashing, until the knight is `want` steps up from the start
        for _ in range(24):
            s = await pg.evaluate(ST)
            if s['far'] >= want or s['sheets']: return s
            if s['busy']: await pg.wait_for_timeout(300); continue
            f = await pg.evaluate(FINGER)
            if not f: bad.append(f'{tag} {why}: no finger {s}'); return s
            if not f['inside'] or not f['reach']: bad.append(f'{tag} {why}: the finger points at something it cannot reach {f}')
            if os.environ.get('DBG'): print(tag, why, f, s)
            await mash(f['x'], f['y'], rnd.choice([2, 3, 4, 6]))
            await pg.wait_for_timeout(rnd.choice([0, 40, 120]))
        for _ in range(40):  # a walk or a fight still going: wait for it
            s = await pg.evaluate(ST)
            if not s['busy']: break
            await pg.wait_for_timeout(250)
        return s

    # あそぶ, mashed
    p = await start_button('#t-new'); await mash(p[0], p[1], 6); await pg.wait_for_timeout(300)
    s = await guided_steps(1, 'first step')
    if s['far'] < 1: bad.append(f'{tag}: the first step did not happen {s}')
    # 帰還 → つづける in the middle of the lesson
    q = await start_button('#quit')
    if q:
        await mash(q[0], q[1], 3); await pg.wait_for_timeout(350)
        n = await start_button('#q-no')
        if n: await mash(n[0], n[1], 3); await pg.wait_for_timeout(300)
    s = await pg.evaluate(ST)
    if s['sheets'] or s['phase'] != 'build': bad.append(f'{tag}: after 帰還 → つづける {s}')
    # 帰還する after one step (the record is still under 2): もう一回 gives the lesson again
    q = await start_button('#quit')
    if q:
        await pg.touchscreen.tap(*q); await pg.wait_for_timeout(350)
        y = await start_button('#q-yes')
        gaps = []
        if y:
            last = None
            for _ in range(4):
                now = asyncio.get_event_loop().time()
                if last is not None: gaps.append(now - last)
                last = now
                await pg.touchscreen.tap(y[0] + rnd.uniform(-8, 8), y[1] + rnd.uniform(-8, 8)); await pg.wait_for_timeout(rnd.choice([0, 0, 10, 30]))
            trail.append(('mash gaps s', [round(g, 2) for g in gaps]))
        for _ in range(30):
            await pg.wait_for_timeout(100)
            if 's-over' in (await pg.evaluate(ST))['sheets']: break
        trail.append(('after 帰還する', await pg.evaluate(ST)))
        await pg.wait_for_timeout(rnd.choice([0, 100, 300]))
        a = await start_button('#o-again')
        if a: await mash(a[0], a[1], 5); await pg.wait_for_timeout(400)
        trail.append(('after もう一回', await pg.evaluate(ST)))
    s = await pg.evaluate(ST)
    slow = gaps and max(gaps) >= 0.42  # the machine was too busy: those taps were not a fast run any more
    if s['far'] < 2 and (s['sheets'] or s['intro'] != 1):
        if slow: print(f'{tag}: (taps too slow on this machine, not checked) {trail}')
        else: bad.append(f'{tag}: a new climb after 帰還 has no lesson {s} {trail}')
    s = await guided_steps(2, 'lesson again')
    if s['far'] < 2 and not s['sheets']: bad.append(f'{tag}: the lesson again did not finish {s}')
    # closed and opened again in the middle (the app killed): あそぶ continues, the finger is back
    await pg.evaluate("()=>{const m=PQ.meta;m.far=1;PQ.saveMeta()}")
    await pg.reload(); await pg.wait_for_timeout(700)
    p = await start_button('#t-new')
    if p: await mash(p[0], p[1], 5); await pg.wait_for_timeout(400)
    s = await guided_steps(2, 'after reopening')
    if s['far'] < 2 and not s['sheets']: bad.append(f'{tag}: could not finish the lesson after reopening {s}')
    if errs: bad.append(f'{tag}: errors {errs[:2]}')
    if warns: bad.append(f'{tag}: unstick x{len(warns)}')
    print(tag, 'end', await pg.evaluate(ST))
    await ctx.close()

async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        for k in range(N):
            await asyncio.gather(*[one(b, lab, vp, 200 + 10 * k + i, bad) for i, (lab, vp) in enumerate(SIZES.items()) if not ONLY or str(200 + 10 * k + i) == ONLY])
        await b.close()
    print('ISSUES'); [print(' -', x) for x in bad]

asyncio.run(main())
