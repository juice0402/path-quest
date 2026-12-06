# 12/7 レビューのお願いの点検（ios-kobo#69）：3回以上遊んで自己ベストを出した結果の画面で、落ち着いてから APP_REVIEW を1回
# usage: python3 tools/test/review_check.py
import asyncio, sys, os, json
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = 'file://' + os.path.abspath(os.path.join(HERE, '../../games/path-quest/index.html'))

def seed(runs, far):
    meta = {'bank': 0, 'far': far, 'seen': 1}
    return ("if(!sessionStorage.getItem('g')){try{localStorage.clear();localStorage.setItem('pathquest.meta.v1',%s);localStorage.setItem('pathquest.runs.v1','%d')}catch(e){}sessionStorage.setItem('g',1)}"
            % (json.dumps(json.dumps(meta)), runs))

async def once(b, runs, far, step, stub=True):
    ctx = await b.new_context(viewport={'width': 393, 'height': 852})
    await ctx.add_init_script(seed(runs, far) + ("window.__rev=[];window.APP_REVIEW=()=>__rev.push(1);" if stub else ""))
    pg = await ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(FILE + '#fxtest'); await pg.wait_for_timeout(800)
    await pg.evaluate("()=>{PQ.newRun()}"); await pg.wait_for_timeout(300)
    await pg.evaluate("s=>{PQ.jump(s);PQ.gameOver('hp')}", step)
    await pg.wait_for_timeout(1200)
    early = await pg.evaluate("()=>(window.__rev||[]).length")
    await pg.wait_for_timeout(2000)
    n = await pg.evaluate("()=>(window.__rev||[]).length")
    over = await pg.evaluate("()=>!document.getElementById('s-over').hidden")
    await ctx.close()
    return early, n, over, errs

async def main():
    bad = []
    def check(ok, msg):
        print(('PASS ' if ok else 'FAIL ') + msg)
        if not ok: bad.append(msg)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        e, n, over, errs = await once(b, 2, 5, 12)
        check(over and e == 0 and n == 1 and not errs, f'3回目で自己ベスト：結果の画面が落ち着いてから1回（1.2秒 {e}・3.2秒 {n}・errs {errs[:1]}）')
        e, n, over, errs = await once(b, 0, 5, 12)
        check(n == 0, f'1回目では呼ばない（{n}）')
        e, n, over, errs = await once(b, 9, 60, 12)
        check(n == 0, f'自己ベストでないときは呼ばない（{n}）')
        e, n, over, errs = await once(b, 9, 5, 12, stub=False)
        check(over and not errs, f'APP_REVIEW がない（Web の工房）ときもエラーなし {errs[:1]}')
        await b.close()
    sys.exit(1 if bad else 0)
asyncio.run(main())
