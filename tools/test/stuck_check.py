# 11/30 止まらないことの点検：歩くとちゅうでエラーが起きても、少しして積み木を置ける状態にもどるか・ボタンの連打で冒険が二重にならないか
# usage: python3 tools/test/stuck_check.py   … 最後の ISSUES の下が空なら問題なし
import asyncio, os
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__))
FILE = 'file://' + os.path.abspath(os.path.join(HERE, '../../games/path-quest/index.html'))
ST = "()=>({phase:PQ.run&&PQ.run.phase,busy:PQ.busy,at:PQ.run&&PQ.run.at,sheets:[...document.querySelectorAll('.sheet')].filter(s=>!s.hidden).map(s=>s.id)})"
MOVE = """()=>{const F=PQ.frontier(),r=PQ.run;for(let k=0;k<r.hand.length;k++)for(const j of F.keys())if(PQ.fits(r.hand[k],j,F))return [j,k];return null}"""

async def main():
    bad = []
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 820, 'height': 1180}, has_touch=True, is_mobile=True)
        await ctx.add_init_script("if(!sessionStorage.getItem('s')){try{localStorage.clear()}catch(e){}sessionStorage.setItem('s',1)}")
        pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(FILE + '#fxtest'); await pg.wait_for_timeout(600)

        # 1 あそぶ mashed: one climb only
        n = await pg.evaluate("()=>{let n=0;const b=document.getElementById('t-new');b.click();const r=PQ.run;for(let k=0;k<6;k++)b.click();return PQ.run===r?1:0}")
        if not n: bad.append('あそぶ mashed: the climb was made again')
        await pg.wait_for_timeout(500)

        # 2 an error in the middle of a walk: back to building
        mv = await pg.evaluate(MOVE)
        # 2a the panel under the walk goes missing: the walk throws, then is tried once more and gets there
        at0 = await pg.evaluate("()=>PQ.run.at")
        await pg.evaluate("([j,k])=>{PQ.place(j,k);const e=PQ.elOf(j);if(e)e.remove()}", mv)
        await pg.wait_for_timeout(3500)
        s2 = await pg.evaluate(ST)
        print('walk with a missing panel', at0, '→', s2)
        if s2['busy'] or s2['phase'] not in ('build', 'reward') or s2['at'] == at0: bad.append(f'a walk that threw did not get there {s2}')
        # 2b a walk toward a panel that is not there at all: back to building (or the result, if that is a dead end)
        mv = await pg.evaluate(MOVE)
        if mv:
            await pg.evaluate("([j,k])=>{PQ.place(j,k);PQ.run.target=987654}", mv)
            await pg.wait_for_timeout(3500)
            s2 = await pg.evaluate(ST)
            print('walk to nowhere', s2)
            if s2['busy'] or (s2['phase'] != 'build' and 's-over' not in s2['sheets']): bad.append(f'a broken walk stays frozen {s2}')
            if 's-over' in s2['sheets']:
                await pg.wait_for_timeout(400); await pg.evaluate("()=>document.getElementById('o-again').click()"); await pg.wait_for_timeout(500)
            s2 = await pg.evaluate(ST)
        mv = await pg.evaluate(MOVE)
        if mv:
            at0 = s2['at']; await pg.evaluate("([j,k])=>PQ.place(j,k)", mv); await pg.wait_for_timeout(3000)
            s3 = await pg.evaluate(ST); print('next move', s3)
            if s3['at'] == at0 and s3['phase'] == 'build' and not s3['sheets']: bad.append(f'cannot move after the recovery {s3}')
        # 3 a walk left half done with nothing on screen (phase walk, not busy)
        await pg.evaluate("()=>{PQ.run.phase='walk';PQ.run.target=-1}")
        await pg.wait_for_timeout(3200)
        s4 = await pg.evaluate(ST); print('lost walk', s4)
        if s4['phase'] == 'walk': bad.append(f'a lost walk is not picked up {s4}')
        # 4 a reward with its sheet gone
        await pg.evaluate("()=>{const r=PQ.run;if(r.phase!=='build')return;r.reward=true;PQ.openReward();document.getElementById('s-reward').hidden=true}")
        await pg.wait_for_timeout(3200)
        s5 = await pg.evaluate(ST); print('lost reward sheet', s5)
        if s5['phase'] == 'reward' and 's-reward' not in s5['sheets']: bad.append(f'the reward sheet does not come back {s5}')
        # 5 the result sheet: a tap right when it shows is ignored
        await pg.evaluate("()=>{PQ.gameOver('quit')}"); await pg.wait_for_timeout(50)
        await pg.evaluate("()=>document.getElementById('o-again').click()")
        s6 = await pg.evaluate(ST); print('tap as the result shows', s6)
        if 's-over' not in s6['sheets']: bad.append('the result sheet was passed by a tap at once')
        await pg.wait_for_timeout(400)
        await pg.evaluate("()=>document.getElementById('o-again').click()"); await pg.wait_for_timeout(300)
        s7 = await pg.evaluate(ST)
        if s7['phase'] != 'build': bad.append(f'もう一回 after a moment does not start {s7}')
        real = [e for e in errs if '987654' not in e]
        if real: bad.append(f'errors {real[:3]}')
        await b.close()
    print('ISSUES'); [print(' -', x) for x in bad]

asyncio.run(main())
