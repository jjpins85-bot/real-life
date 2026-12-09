"""Next-week scenarios for a preview: each team's seed distribution overall and by each game's result, game win
probabilities, quarterfinal matchup odds and the conditional checks printed at the bottom (edit those per week).
usage: python3 scenarios.py 2026      writes data/scenarios_2026.json (not a dashboard dataset)
Same model as odds.py; best used for the final week or two, when seeding and tiebreaks matter."""
import sys, os, json, numpy as np, collections, csv
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
Y = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
rng = np.random.default_rng(Y)
_g = list(csv.DictReader(open('data/games.csv', encoding='utf-8'))); _s = list(csv.DictReader(open('data/seasons.csv', encoding='utf-8')))
GA = [{'season': int(g['season']), 'code': 'R' if g['category'] == 'Regular Season' else g['game_type'], 'winner': g['winner'], 'loser': g['loser'],
       'wpts': float(g['winner_pts']), 'lpts': float(g['loser_pts']), 'tie': g['tie'] == 'Y'} for g in _g]
S = [{'season': int(s['season']), 'owner': s['owner']} for s in _s]
N, PRIOR = 400000, 3
teams = sorted(s['owner'] for s in S if s['season'] == Y); T = len(teams); ix = {o: i for i, o in enumerate(teams)}
played = [g for g in GA if g['season'] == Y and g['code'] == 'R']
_sch = json.load(open('data/schedule_%d.json' % Y))['future']; nxt = min(w for w, a, b in _sch)
fut = [x for x in _sch if x[0] == nxt]
games = [(ix[a], ix[b]) for w, a, b in fut]
wins = np.zeros(T); pf = np.zeros(T); cnt = np.zeros(T)
for g in played:
    a, b = ix[g['winner']], ix[g['loser']]
    pf[a] += g['wpts']; pf[b] += g['lpts']; cnt[a] += 1; cnt[b] += 1
    if g['tie']: wins[a] += .5; wins[b] += .5
    else: wins[a] += 1
recent = [p for g in GA if g['code'] == 'R' and 2021 <= g['season'] <= 2025 for p in (g['wpts'], g['lpts'])]
now = [p for g in played for p in (g['wpts'], g['lpts'])]
sd = float(np.std(recent + now)); lg = pf.sum() / cnt.sum()
mu = (pf + PRIOR * lg) / (cnt + PRIOR)
sc = rng.normal(mu, sd, size=(N, T))
W = np.tile(wins, (N, 1)); P = np.tile(pf, (N, 1)) + sc
res = {}
for gi, (a, b) in enumerate(games):
    aw = sc[:, a] > sc[:, b]; res[gi] = aw
    W[:, a] += aw; W[:, b] += ~aw
order = np.argsort(-(W * 1e6 + P), axis=1)
seed = np.empty_like(order); np.put_along_axis(seed, order, np.arange(1, T + 1)[None, :].repeat(N, 0), axis=1)
out = {'mu': {o: round(float(mu[ix[o]]), 1) for o in teams}, 'sd': round(sd, 1), 'standings': {}, 'games': []}
for o in teams:
    i = ix[o]
    out['standings'][o] = {'w': float(wins[i]), 'pf': round(float(pf[i]), 2), 'seed_dist': {k: round(float((seed[:, i] == k).mean()), 4) for k in range(1, 13) if (seed[:, i] == k).mean() > 0.0005},
                           'p_playoffs': round(float((seed[:, i] <= 6).mean()), 4)}
for gi, (a, b) in enumerate(games):
    aw = res[gi]; A, B = teams[a], teams[b]
    g = {'a': A, 'b': B, 'p_a_wins': round(float(aw.mean()), 3), 'mu_a': round(float(mu[a]), 1), 'mu_b': round(float(mu[b]), 1)}
    for who, mask in ((A + ' wins', aw), (B + ' wins', ~aw)):
        g[who] = {o: {k: round(float((seed[mask, ix[o]] == k).mean()), 3) for k in range(1, 13) if (seed[mask, ix[o]] == k).mean() > 0.005} for o in teams}
    out['games'].append(g)
# quarterfinal matchups: 3 v 6 and 4 v 5 (no reseeding: 1 plays the 4/5 winner, 2 plays the 3/6 winner)
qf = collections.Counter()
for k in range(0, N, 20):
    s = {seed[k, i]: teams[i] for i in range(T)}
    qf[(s[3], s[6])] += 1; qf[(s[4], s[5])] += 1
tot = N // 20
out['qf'] = sorted([(a + ' (3) vs ' + b + ' (6)' if True else '', round(c / tot, 3)) for (a, b), c in qf.items()], key=lambda x: -x[1])
out['qf_raw'] = sorted([[a, b, round(c / tot, 3)] for (a, b), c in qf.items()], key=lambda x: -x[2])
# exact outcome table for the playoff race: Mike/Simon x Bill/Marchozzi
json.dump(out, open('data/scenarios_%d.json' % Y, 'w'), indent=1)
for o in sorted(teams, key=lambda o: -out['standings'][o]['p_playoffs']): print(o, out['standings'][o])
for g in out['games']: print(g['a'], 'vs', g['b'], g['p_a_wins'], g['mu_a'], g['mu_b'])
print(out['qf_raw'][:12])

# ---- per-week checks: edit these for the week's storylines (index = position of the game in data/schedule file) ----
def p_in(mask, who, maxseed=6):
    return round(float((seed[mask, ix[who]] <= maxseed).mean()), 3)
for gi, (a, b) in enumerate(games):
    print('if %s beats %s:' % (teams[a], teams[b]), {o: p_in(res[gi], o) for o in teams if 0 < out['standings'][o]['p_playoffs'] < 1})
    print('if %s beats %s:' % (teams[b], teams[a]), {o: p_in(~res[gi], o) for o in teams if 0 < out['standings'][o]['p_playoffs'] < 1})
