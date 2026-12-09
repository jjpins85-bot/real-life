# Real Life pipeline

Everything that builds the Real Life history site (`../index.html`) and feeds the Claude dashboard.
League: ESPN 168095. Site: https://jjpins85-bot.github.io/real-life/

## Folder

| Path | What it is |
|---|---|
| `data/*.csv` | The 16 datasets the page reads (games, seasons, bios, recaps, odds, leverage, draft, team_weeks, tradeSides, traits, skills, odds<Y>, upcoming<Y>, lineups<Y>, pct, features) |
| `data/espn<Y>.json` | Raw ESPN pull for the season (git-ignored: has ESPN member ids) |
| `data/schedule_<Y>.json` | Written by `refresh.py`: last completed week and the remaining regular-season games |
| `espn_pull.js` | Browser snippet that pulls a season from ESPN (needs Jason's signed-in browser) |
| `refresh.py <Y>` | Rebuilds that season's rows of games, seasons, lineups<Y>, team_weeks, draft, tradeSides |
| `odds.py <Y>` | Playoff odds by week, leverage, upcoming-game leverage (stops itself once the regular season is over) |
| `scenarios.py <Y>` | Final-week scenario sim: conditional odds per game result, tiebreak margins, seeds (writes `data/scenarios_<Y>.json`) |
| `page.html`, `shell/` | Clean page source and the standalone wrapper (head, d3, `window.dash` shim, GoatCounter tail) |
| `build_site.py <out> "<as of>"` | Bakes the standalone site with Playwright |

## Weekly run

1. **Pull.** In the browser pane on fantasy.espn.com, run `espn_pull.js` with `YEAR` and `LAST` (last completed week), then fetch `window.__R` and save it as `data/espn<Y>.json` (see the comment at the top of the file).
2. **Rebuild.** `python3 refresh.py 2026 && python3 odds.py 2026` (add `python3 scenarios.py 2026` in the final regular-season week).
3. **Write.** Previews and reports go in `data/features.csv` (id, season, as_of_week, kicker, title, body, order). Body paragraphs are separated by blank lines; a paragraph starting `## ` renders as a subheading. Fact-check every number against the CSVs before publishing.
4. **Dashboard.** Upload each changed CSV as an asset on the dashboard artifact and point its `datasets/<id>` doc at the new blob; edit `files/index.html` only for page changes.
5. **Site.** `python3 build_site.py ../index.html "2008 through 2026 Week N, as of <date>."`, then commit and push. Pages redeploys in about a minute.

## Rules baked into the numbers

- Seeding: wins, then total points. Six make the playoffs, no reseeding (1 plays the 4/5 winner, 2 plays the 3/6 winner). Weeks 15 to 17 are the playoffs.
- Odds model: weekly score ~ Normal(mu, sd); mu shrinks points-per-game toward the league average with 3 phantom games; sd from 2021+ scores.
- History tables leave out consolation games except the 3rd place game.
- Owner rankings: 12 / 6 / 2 / 1 per title / 2nd / 3rd / playoff berth, plus 0.5 per net win and 1 per 100 points above average.

## New season checklist

1. Add the new owners (if any) to `NICK` in `refresh.py`, and bios to `data/bios.csv`.
2. After the draft, run the pull with `LAST = 0` so `refresh.py` writes the draft rows (expected finish uses past non-keeper picks).
3. Copy `odds<last year>.csv` handling: `odds.py <Y>` writes `odds<Y>.csv` and `upcoming<Y>.csv`; the page reads `odds2026`/`upcoming2026`/`lineups2026` by name, so update those dataset ids in `page.html` (and the dashboard) when the year turns over.
4. Check ESPN settings (`view=mSettings`: playoffTeamCount, playoffSeedingRule, regular-season length) still match the code: `PT = 6` in `odds.py`, the hard-coded 6-team bracket in `scenarios.py`, and the schedule split in `refresh.py`.
