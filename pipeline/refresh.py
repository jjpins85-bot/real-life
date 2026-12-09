"""Refresh every row of the season in progress in the dashboard datasets from data/espn<YEAR>.json
(the ESPN pull made with espn_pull.js, through the last completed week).
usage: python3 refresh.py 2026
Reads and rewrites data/*.csv in place; writes data/schedule_<YEAR>.json (remaining games) for odds.py.
New owner? Add his full ESPN name to NICK."""
import json, csv, collections, io
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
R = json.load(open("data/espn%d.json" % Y))

NICK = {'Brent Cohen': 'Brent', 'Colin Robert': 'Colin', 'Dennis Smith': 'Denny', 'Eric Simon': 'Simon', 'Jason Needles': 'Jason',
        'Jeffrey Marchozzi': 'Marchozzi', 'Joe Matt': 'Joe', 'Justin Clark': 'Justin', 'Keith Galanaugh': 'Keith', 'Kyle Goodman': 'Moose',
        'Mike Filipone': 'Mike', 'William Leonard': 'Bill'}
POS = {1: 'QB', 2: 'RB', 3: 'WR', 4: 'TE', 5: 'K', 16: 'D/ST'}
SLOT = {0: 'QB', 2: 'RB', 3: 'RB/WR', 4: 'WR', 6: 'TE', 16: 'D/ST', 17: 'K', 20: 'Bench', 21: 'IR', 23: 'FLEX'}
mem = {m[0]: NICK[(m[1] + ' ' + m[2]).title()] for m in R['members']}
OWN = {t[0]: mem[t[3]] for t in R['teams']}
TEAM = {t[0]: t[2] for t in R['teams']}
players = {int(k): (v[0], POS.get(v[1], str(v[1]))) for k, v in R['players'].items()}
pname = lambda p: players.get(p, ('Unknown player %d' % p, ''))[0]
ppos = lambda p: players.get(p, ('', ''))[1]
done = sorted({g[0] for g in R['schedule'] if g[5] != 'UNDECIDED' and g[6] == 'NONE'})
LAST = max(done)

def rd(fn):
    return list(csv.DictReader(open('data/%s.csv' % fn, encoding='utf-8')))
def wr(fn, rows, cols=None):
    cols = cols or list(rows[0].keys())
    b = io.StringIO(); w = csv.DictWriter(b, fieldnames=cols, lineterminator='\n', extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    open('data/%s.csv' % fn, 'w', encoding='utf-8').write(b.getvalue())
def f2(x): return ('%.2f' % x).rstrip('0').rstrip('.') if isinstance(x, float) else x

# ---- games ----
games = [g for g in rd('games') if g['season'] != str(Y)]
cols = list(rd('games')[0].keys())
new = []
for wk in done:
    n = 0
    for w, h, hp, a, ap, win, tier in R['schedule']:
        if w != wk or tier != 'NONE': continue
        n += 1
        tie = win == 'TIE'
        W, L, Wp, Lp = (h, a, hp, ap) if win in ('HOME', 'TIE') else (a, h, ap, hp)
        new.append({'game_id': '%d-%02d-%d' % (Y, wk, n), 'season': Y, 'week': wk, 'category': 'Regular Season', 'game_type': 'Regular Season',
                    'winner': OWN[W], 'winner_team': TEAM[W], 'winner_pts': round(Wp, 2), 'loser': OWN[L], 'loser_team': TEAM[L], 'loser_pts': round(Lp, 2),
                    'margin': round(Wp - Lp, 2), 'tie': 'Y' if tie else 'N'})
wr('games', games + new, cols)
# ---- seasons ----
scols = list(rd('seasons')[0].keys())
seasons = [s for s in rd('seasons') if s['season'] != str(Y)]
for t in sorted(R['teams'], key=lambda t: t[4]):
    tid, ab, name, own, seed, w, l, ti, pf, pa, acq, trd = t
    seasons.append({'season': Y, 'owner': OWN[tid], 'team': name, 'franchise': tid, 'seed': seed, 'final_rank': '', 'w': w, 'l': l, 't': ti,
                    'pf': round(pf, 2), 'pa': round(pa, 2), 'status': 'In progress', 'acquisitions': acq, 'trades': trd, 'teams': 12, 'playoff_teams': 6})
wr('seasons', seasons, scols)
fut = [[w, OWN[h], OWN[a]] for w, h, hp, a, ap, win, tier in R['schedule'] if win == 'UNDECIDED' and tier == 'NONE']
json.dump({'last_done': LAST, 'future': fut}, open('data/schedule_%d.json' % Y, 'w'))

# ---- lineups, team weeks ----
late = set()
for tid, w, typ, team, pdt, xdt, items, rel in R['tx']:
    if typ not in ('WAIVER', 'FREEAGENT'): continue
    when = xdt or pdt
    for it, p, frm, to in items:
        if it != 'ADD' or not when: continue
        kick = R['sch'].get('%d|%s' % (w, R['pt'].get('%d|%d' % (w, p))))
        if kick and when > kick: late.add((w, to, p))
box = [b for b in R['box'] if b[0] <= LAST]
lu, started, rostered, tw = [], collections.defaultdict(lambda: [0, 0.0]), collections.defaultdict(set), collections.defaultdict(list)
for w, t, p, slot, pt in box:
    st = slot not in (20, 21)
    lu.append({'season': Y, 'week': w, 'owner': OWN[t], 'player': pname(p), 'position': ppos(p), 'slot': SLOT.get(slot, str(slot)),
               'starter': 'Y' if st else 'N', 'points': pt})
    rostered[(t, p)].add(w)
    if st: started[(t, p)][0] += 1; started[(t, p)][1] += pt
    tw[(w, t)].append((p, slot, pt))
wr('lineups%d' % Y, lu, ['season', 'week', 'owner', 'player', 'position', 'slot', 'starter', 'points'])
twc = list(rd('team_weeks')[0].keys())
tws = [r for r in rd('team_weeks') if r['season'] != str(Y)]
for w, mp, t, score in sorted(R['tot']):
    if w > LAST: continue
    ent = tw[(w, t)]; starters = [e for e in ent if e[1] not in (20, 21)]
    avail = [e for e in ent if e[1] != 21 and (w, t, e[0]) not in late]
    bypos = collections.defaultdict(list)
    for p, slot, pt in avail: bypos[ppos(p)].append(pt)
    for k in bypos: bypos[k].sort(reverse=True)
    opt, flex = 0, []
    for pos, n in {'QB': 1, 'RB': 2, 'WR': 2, 'TE': 1, 'D/ST': 1, 'K': 1}.items():
        opt += sum(bypos[pos][:n])
        if pos in ('RB', 'WR', 'TE'): flex += bypos[pos][n:]
    opt += max(flex) if flex else 0
    bench = sum(e[2] for e in ent if e[1] == 20)
    tws.append({'season': Y, 'week': w, 'week_type': 'Regular Season', 'owner': OWN[t], 'score': score, 'bench_pts': round(bench, 2),
                'optimal_pts': round(opt, 2), 'pts_left_on_bench': round(max(0, opt - score), 2), 'efficiency': round(score / opt, 4) if opt else '',
                'zero_pt_starters': sum(1 for e in starters if e[2] <= 0), 'lineup_complete': 'Y' if abs(sum(e[2] for e in starters) - score) < 0.05 else 'N'})
wr('team_weeks', tws, twc)

# ---- draft (season to date; new season: picks are added, expected finish from past non-keeper picks) ----
dcols = list(rd('draft')[0].keys())
draft = rd('draft')
pts = {int(k): v for k, v in R['pts'].items()}
for d in R['draft']: pts.setdefault(d[4], 0.0)
posrank = {}
for pos in set(POS.values()):
    for i, p in enumerate(sorted([p for p in pts if ppos(p) == pos], key=lambda p: -pts[p])): posrank[p] = i + 1
pick = {d[0]: d for d in R['draft']}
if not any(r['season'] == str(Y) for r in draft):
    hist = collections.defaultdict(list)
    for r in draft:
        if 2009 <= int(r['season']) < Y and r['pos_finish_rank'] and r['keeper'] != 'Y': hist[(r['position'], int(r['pos_drafted_rank']))].append(int(r['pos_finish_rank']))
    taken = collections.Counter()
    for ov, rd_, rp, t, p, kp in sorted(R['draft']):
        taken[ppos(p)] += 1; v = [f for k in range(taken[ppos(p)] - 2, taken[ppos(p)] + 3) for f in hist.get((ppos(p), k), [])]
        draft.append({'season': str(Y), 'overall': ov, 'round': rd_, 'round_pick': rp, 'owner': OWN[t], 'player': pname(p), 'position': ppos(p),
                      'pos_drafted_rank': taken[ppos(p)], 'expected_finish': round(sum(v) / len(v), 1) if v else '', 'keeper': '', 'keeper_year': '', 'keeper_orig_round': ''})
for r in draft:
    if r['season'] != str(Y): continue
    ov, rd_, rp, t, p, kp = pick[int(r['overall'])]
    assert pname(p) == r['player'], (r['player'], pname(p))
    r['season_pts'] = pts.get(p, 0.0); r['pos_finish_rank'] = posrank.get(p, '')
    r['value_vs_typical'] = round(float(r['expected_finish']) - posrank[p], 1) if r['expected_finish'] and p in posrank else ''
    s = started.get((t, p), [0, 0.0]); r['starts_for_drafter'] = s[0]; r['starter_pts_for_drafter'] = round(s[1], 2)
wr('draft', draft, dcols)

# ---- trades this season (ESPN log + roster jumps), joined to existing trade_sides format ----
byid = {t[0]: t for t in R['tx']}
found = {}
for t in R['tx']:
    if t[2] in ('TRADE_ACCEPT', 'TRADE_UPHOLD'):
        for c in [t] + ([byid[t[7]]] if t[7] in byid else []):
            its = [i for i in c[6] if i[0] == 'TRADE']
            if its: found[frozenset(i[1] for i in its)] = (t[1], its); break
ros = collections.defaultdict(dict)
for w, t, p, slot, pt in box: ros[w][p] = t
addw = collections.defaultdict(set)
for t in R['tx']:
    if t[2] in ('WAIVER', 'FREEAGENT'):
        for it, p, frm, to in t[6]:
            if it == 'ADD': addw[(p, to)].add(t[1])
weeks = sorted(ros); jumps = collections.defaultdict(list)
for a_, b_ in zip(weeks, weeks[1:]):
    for p, t in ros[a_].items():
        t2 = ros[b_].get(p)
        if t2 and t2 != t and not any(a_ <= w <= b_ + 1 for w in addw[(p, t2)]):
            jumps[(b_, frozenset((t, t2)))].append(['TRADE', p, t, t2])
for (w, pair), its in jumps.items():
    ids = frozenset(i[1] for i in its)
    if not any(ids & k for k in found): found[ids] = (w, its)
games26 = [g for g in new]
def record(o, before):
    w = l = ti = 0
    for g in games26:
        if g['week'] >= before: continue
        if g['tie'] == 'Y' and o in (g['winner'], g['loser']): ti += 1
        elif g['winner'] == o: w += 1
        elif g['loser'] == o: l += 1
    return '%d-%d' % (w, l) + ('-%d' % ti if ti else '')
tcols = list(rd('tradeSides')[0].keys())
sides = [s for s in rd('tradeSides') if s['season'] != str(Y)]
for n, (k, (w, its)) in enumerate(sorted(found.items(), key=lambda kv: kv[1][0])):
    tid = '%d-T%d' % (Y, n + 1); teams = sorted({OWN[i[3]] for i in its} | {OWN[i[2]] for i in its})
    for o in teams:
        recv = [i for i in its if OWN[i[3]] == o]
        sp = sum(l[4] for i in recv for l in box if l[2] == i[1] and OWN[l[1]] == o and l[0] >= w and l[3] not in (20, 21))
        sides.append({'season': Y, 'week': w, 'trade_id': tid, 'owner': o, 'role': 'Season in progress', 'partner': ', '.join(x for x in teams if x != o),
                      'record_at_trade': record(o, w), 'playoff_odds_before': '', 'received': '; '.join('%s (%s)' % (pname(i[1]), ppos(i[1])) for i in recv),
                      'future_keepers_received': 0, 'future_keepers_given': 0, 'kept_in': 0, 'kept_out': 0, 'next_year_pts_of_keepers': '',
                      'starter_pts_received_rest_of_season': round(sp, 1), 'made_playoffs': '', 'final_finish': '', 'won_title': ''})
wr('tradeSides', sides, tcols)
print('through week', LAST, '| games', len(new), '| lineups', len(lu), '| late adds', len(late), '| trades', len(found))
print('lineups complete', sum(1 for r in tws if r['season'] == Y and r['lineup_complete'] == 'Y'), 'of', sum(1 for r in tws if r['season'] == Y))
for s in seasons[-12:]: print(s['seed'], s['owner'], s['w'], s['l'], s['t'], s['pf'])
print(fut)
