"""Playoff odds for the season in progress, after every week played, plus the leverage of each game played and of next week's games.
Model: each team's weekly score ~ Normal(mean, sd). Mean = its points per game so far, pulled toward the league
average as if it had played 3 extra league-average games; sd = spread of all scores (2021 on). Seeding: wins, then total
points (the league's tiebreaker; reproduces ESPN's seeds for every past season). Uses the real remaining schedule.
usage: python3 odds.py 2026        (reads data/games.csv, data/seasons.csv, data/schedule_2026.json)
writes: data/odds2026.csv, data/upcoming2026.csv, and replaces this season's rows in data/odds.csv and data/leverage.csv"""
import sys, os, csv, json, io, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, 'data')
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
N, PRIOR, PT = 100000, 3, 6
rng = np.random.default_rng(Y)
rd = lambda f: list(csv.DictReader(open(os.path.join(DATA, f + '.csv'), encoding='utf-8')))
def wr(f, rows, cols):
    b = io.StringIO(); w = csv.DictWriter(b, fieldnames=cols, lineterminator='\n', extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    open(os.path.join(DATA, f + '.csv'), 'w', encoding='utf-8').write(b.getvalue())
games = [g for g in rd('games') if g['category'] == 'Regular Season']
teams = sorted(s['owner'] for s in rd('seasons') if int(s['season']) == Y); T = len(teams); ix = {o: i for i, o in enumerate(teams)}
played = [g for g in games if int(g['season']) == Y]
sched = collections.defaultdict(list)
for g in played: sched[int(g['week'])].append((ix[g['winner']], ix[g['loser']], float(g['winner_pts']), float(g['loser_pts'])))
future = collections.defaultdict(list)
for w, a, b in json.load(open(os.path.join(DATA, 'schedule_%d.json' % Y)))['future']: future[w].append((ix[a], ix[b]))
done = sorted(sched); allw = done + sorted(future)
recent = [float(g[k]) for g in games if 2021 <= int(g['season']) < Y for k in ('winner_pts', 'loser_pts')]
now = [float(g[k]) for g in played for k in ('winner_pts', 'loser_pts')]
sd = float(np.std(recent + now)); lg0 = float(np.mean(recent))

def simulate(wi):
    wins = np.zeros(T); pf = np.zeros(T); cnt = np.zeros(T)
    for w in done[:wi]:
        for a, b, pa, pb in sched[w]:
            pf[a] += pa; pf[b] += pb; cnt[a] += 1; cnt[b] += 1
            if pa == pb: wins[a] += .5; wins[b] += .5
            else: wins[a] += 1
    lg = lg0 if wi == 0 else pf.sum() / cnt.sum()
    mu = (pf + PRIOR * lg) / (cnt + PRIOR)
    Wn = np.tile(wins, (N, 1)); Pn = np.tile(pf, (N, 1)); first = {}
    for k, w in enumerate(allw[wi:]):
        sc = rng.normal(mu, sd, size=(N, T))
        gl = [(a, b) for a, b, *_ in sched[w]] if w in sched else future[w]
        for gi, (a, b) in enumerate(gl):
            aw = sc[:, a] > sc[:, b]
            Wn[:, a] += aw; Wn[:, b] += ~aw; Pn[:, a] += sc[:, a]; Pn[:, b] += sc[:, b]
            if k == 0: first[gi] = (a, b, aw)
    order = np.argsort(-(Wn * 1e6 + Pn), axis=1)
    seed = np.empty_like(order); np.put_along_axis(seed, order, np.arange(1, T + 1)[None, :].repeat(N, 0), axis=1)
    return Wn, seed, first

odds, lev, upcoming = [], [], []
for wi in range(len(done) + 1):
    if wi == len(allw): break                      # regular season over: nothing left to simulate
    Wn, seed, first = simulate(wi)
    made = seed <= PT
    for o in teams:
        i = ix[o]
        odds.append({'season': Y, 'week': wi, 'owner': o, 'p_playoffs': round(float(made[:, i].mean()), 3), 'p_bye': round(float((seed[:, i] <= 2).mean()), 3),
                     'p_last': round(float((seed[:, i] == T).mean()), 3), 'proj_wins': round(float(Wn[:, i].mean()), 2)})
    gl = sched[allw[wi]] if wi < len(done) else [(a, b, None, None) for a, b in future[allw[wi]]]
    for gi, g in enumerate(gl):
        a, b, aw = first[gi]
        pa_w, pa_l, pb_w, pb_l = made[aw, a].mean(), made[~aw, a].mean(), made[~aw, b].mean(), made[aw, b].mean()
        r = {'a_before': round(float(made[:, a].mean()), 3), 'b_before': round(float(made[:, b].mean()), 3), 'a_if_win': round(float(pa_w), 3),
             'a_if_loss': round(float(pa_l), 3), 'b_if_win': round(float(pb_w), 3), 'b_if_loss': round(float(pb_l), 3), 'leverage': round(float(pa_w - pa_l + pb_w - pb_l), 3)}
        if wi < len(done):
            lev.append({'season': Y, 'week': allw[wi], 'winner': teams[a], 'loser': teams[b], 'wpts': g[2], 'lpts': g[3], 'w_before': r['a_before'],
                        'l_before': r['b_before'], 'w_if_win': r['a_if_win'], 'w_if_loss': r['a_if_loss'], 'l_if_win': r['b_if_win'], 'l_if_loss': r['b_if_loss'], 'leverage': r['leverage']})
        else:
            upcoming.append({'week': allw[wi], 'team_a': teams[a], 'team_b': teams[b], **r})
wr('odds%d' % Y, odds, ['season', 'week', 'owner', 'p_playoffs', 'p_bye', 'p_last', 'proj_wins'])
wr('upcoming%d' % Y, upcoming, ['week', 'team_a', 'team_b', 'a_before', 'b_before', 'a_if_win', 'a_if_loss', 'b_if_win', 'b_if_loss', 'leverage'])
o_all = [r for r in rd('odds') if int(r['season']) != Y] + odds
wr('odds', o_all, ['season', 'week', 'owner', 'p_playoffs'])
l_old = rd('leverage'); wr('leverage', [r for r in l_old if int(r['season']) != Y] + lev, list(l_old[0].keys()))
cur = [r for r in odds if r['week'] == len(done)]
for r in sorted(cur, key=lambda r: -r['p_playoffs']): print(r['owner'], r['p_playoffs'], r['p_bye'], r['p_last'])
for u in sorted(upcoming, key=lambda u: -u['leverage']): print(u['team_a'], 'vs', u['team_b'], u['leverage'])
