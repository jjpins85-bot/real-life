"""Build the GitHub Pages site (one self-contained HTML file) from page.html + data/*.csv, then bake every tab
in a headless browser so the file reads without JavaScript and runs live with it.
usage: python3 build_site.py <out.html> "<footer as-of text>"
  e.g. python3 build_site.py ../index.html "2008 through 2026 Week 13, as of Dec 8, 2026."
Needs: Python playwright with Chromium, beautifulsoup4 not required."""
import sys, json, glob, os, asyncio
HERE = os.path.dirname(os.path.abspath(__file__))
out, asof = sys.argv[1], sys.argv[2]
DATASETS = ['games', 'seasons', 'bios', 'recaps', 'odds', 'leverage', 'draft', 'team_weeks', 'tradeSides', 'traits', 'skills',
            'odds2026', 'upcoming2026', 'lineups2026', 'pct', 'features']
csv = {k: open(os.path.join(HERE, 'data', k + '.csv'), encoding='utf-8').read() for k in DATASETS}
head = open(os.path.join(HERE, 'shell', 'head.html'), encoding='utf-8').read()
tail = open(os.path.join(HERE, 'shell', 'tail.html'), encoding='utf-8').read()
page = open(os.path.join(HERE, 'page.html'), encoding='utf-8').read()
# the baked file shows every tab with a heading; this script undoes that when JavaScript runs
cleanup = ('<script>document.querySelectorAll("#game-rec-grid,#season-rec-grid,#streak-rec-grid").forEach(g=>g.replaceChildren());'
           'document.querySelectorAll(".nj-static-h").forEach(e=>e.remove());</script>\n')
i = page.index('\n<script>'); page = page[:i] + '\n' + cleanup + page[i:]
foot = ('<p class="nj-foot">Data from ESPN Fantasy (league 168095), ' + asof + ' Records cover regular season and playoff games, '
        'including the 3rd place game; other consolation games are left out.</p>\n')
init = '<script>window.addEventListener("load", () => dash._init(' + json.dumps(csv) + '));</script>'
html = head + page + '\n' + foot + '</div>\n' + init + tail
tmp = out + '.tmp.html'; open(tmp, 'w', encoding='utf-8').write(html)

NAMES = {'overview': 'Overview', 'now': '2026 season', 'power': 'All-time rankings', 'records': 'Record book', 'h2h': 'Head to head: Jason vs Brent',
         'owners': 'Owner profile: Jason', 'halves': 'Seasons', 'draft': 'Draft', 'games': 'Game log'}
async def bake():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(); pg = await b.new_page(viewport={'width': 1280, 'height': 900})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*', lambda r: r.abort() if 'zgo.at' in r.request.url else r.continue_())
        await pg.goto('file://' + os.path.abspath(tmp)); await pg.wait_for_timeout(2000)
        for t in NAMES:
            await pg.click('#tab-' + t); await pg.wait_for_timeout(500)
        await pg.click('#tab-overview'); await pg.wait_for_timeout(300)
        html = await pg.evaluate("""(names) => {
          document.querySelectorAll('.nj-page').forEach((sec) => { sec.hidden = false;
            const h = document.createElement('h2'); h.className = 'nj-static-h'; h.textContent = names[sec.id] || sec.id; sec.before(h); });
          document.querySelector('.nj-static-h').remove();
          const tip = document.getElementById('tip'); tip.style.opacity = 0; tip.replaceChildren();
          document.documentElement.classList.remove('js'); if (!document.documentElement.className) document.documentElement.removeAttribute('class');
          return '<!DOCTYPE html>\\n' + document.documentElement.outerHTML; }""", NAMES)
        await b.close()
        return html, errs
baked, errs = asyncio.run(bake())
os.remove(tmp)
if errs: raise SystemExit('page errors: %s' % errs)
open(out, 'w', encoding='utf-8').write(baked)
print('built', out, len(baked))
