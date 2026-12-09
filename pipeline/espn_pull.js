// ESPN pull for one season of Real Life (ESPN league 168095).
// Run in the Claude browser pane on fantasy.espn.com while signed in (javascript_tool). Two calls:
//   1) paste this file with YEAR and LAST set; it starts the pull and waits ~40s, returning the log
//      (LAST = last COMPLETED regular-season week; use the league's status.latestScoringPeriod - 1 mid-week)
//   2) run:  'R|' + JSON.stringify(window.__R) + '|END'
//      The result is too big to show, so the tool saves it to a file. Extract it with:
//      python3 -c "import json,re,sys; t=json.load(open(sys.argv[1]))[0]['text']; s=json.loads(t[:t.rindex('\"')+1]);
//                  open('data/espn%s.json' % sys.argv[2],'w').write(re.match(r'R\|(.*)\|END$', s, re.S).group(1))" <saved file> <YEAR>
const YEAR = 2026, LAST = 13;
const B = 'https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl', L = 168095, y = YEAR, last = LAST;
const get = async (u, h = {}) => { for (let k = 0; k < 4; k++) { try { const r = await fetch(u, {credentials: 'include', headers: h}); if (r.ok) return await r.json(); } catch (e) {} await new Promise((r) => setTimeout(r, 1000)); } return null; };
const url = (v) => `${B}/seasons/${y}/segments/0/leagues/${L}?${v}`;
window.__R = null; window.__Rlog = [];
(async () => {
  const R = {season: y, draft: [], box: [], tot: [], players: {}, pts: {}, teams: [], tx: [], last, pt: {}, sch: {}, members: [], schedule: []};
  const base = await get(url('view=mDraftDetail&view=mTeam&view=mSettings&view=mStatus&view=mMatchupScore'));
  R.members = base.members.map((m) => [m.id, m.firstName, m.lastName]);
  R.teams = base.teams.map((t) => [t.id, t.abbrev, (t.name || '').trim(), t.owners[0], t.playoffSeed, t.record.overall.wins, t.record.overall.losses, t.record.overall.ties,
    t.record.overall.pointsFor, t.record.overall.pointsAgainst, t.transactionCounter.acquisitions, t.transactionCounter.trades]);
  R.schedule = base.schedule.map((g) => [g.matchupPeriodId, g.home?.teamId, g.home?.totalPoints, g.away?.teamId, g.away?.totalPoints, g.winner, g.playoffTierType]);
  R.draft = base.draftDetail.picks.map((p) => [p.overallPickNumber, p.roundId, p.roundPickNumber, p.teamId, p.playerId, p.keeper ? 1 : 0]);
  for (let w = 1; w <= last; w++) {
    const j = await get(url(`view=mBoxscore&view=mMatchupScore&scoringPeriodId=${w}`));
    for (const g of j.schedule || []) for (const side of [g.home, g.away]) {
      if (!side) continue;
      const pts = side.pointsByScoringPeriod || {}; if (!(String(w) in pts)) continue;
      R.tot.push([w, g.matchupPeriodId, side.teamId, pts[w]]);
      const ros = side.rosterForCurrentScoringPeriod || side.rosterForMatchupPeriod; if (!ros) continue;
      for (const e of ros.entries || []) {
        const pe = e.playerPoolEntry || {}, pl = pe.player || {};
        if (pl.id != null) { if (!R.players[pl.id]) R.players[pl.id] = [pl.fullName, pl.defaultPositionId, pl.proTeamId]; R.pt[w + '|' + pl.id] = pl.proTeamId; }
        R.box.push([w, side.teamId, e.playerId, e.lineupSlotId, Math.round((pe.appliedStatTotal ?? 0) * 100) / 100]);
      }
    }
  }
  const seen = new Set(); R.box = R.box.filter((r) => { const k = r.join('|'); if (seen.has(k)) return false; seen.add(k); return true; });
  const s3 = new Set(); R.tot = R.tot.filter((r) => { const k = r.join('|'); if (s3.has(k)) return false; s3.add(k); return true; });
  const ids = [...new Set([...R.draft.map((d) => d[4]), ...R.box.map((b) => b[2])])];
  for (let i = 0; i < ids.length; i += 150) {   // season points under league scoring (no "limit" in the filter: it breaks the query)
    const j = await get(url('view=kona_player_info'), {'x-fantasy-filter': JSON.stringify({players: {filterIds: {value: ids.slice(i, i + 150)}}})});
    for (const p of j?.players || []) {
      const pl = p.player; if (!R.players[pl.id]) R.players[pl.id] = [pl.fullName, pl.defaultPositionId, pl.proTeamId];
      const st = (pl.stats || []).find((s) => s.seasonId === y && s.scoringPeriodId === 0 && s.statSourceId === 0 && s.statSplitTypeId === 0);
      if (st) R.pts[pl.id] = Math.round((st.appliedTotal ?? 0) * 100) / 100;
    }
  }
  for (let w = 0; w <= last + 1; w++) {
    const j = await get(url(`view=mTransactions2&scoringPeriodId=${w}`));
    for (const t of j?.transactions || []) if (t.status === 'EXECUTED')
      R.tx.push([t.id, w, t.type, t.teamId, t.proposedDate || null, t.processDate || null, (t.items || []).map((i) => [i.type, i.playerId, i.fromTeamId, i.toTeamId]), t.relatedTransactionId || null]);
  }
  const s2 = new Set(); R.tx = R.tx.filter((t) => { if (s2.has(t[0])) return false; s2.add(t[0]); return true; });
  const sc = await get(`${B}/seasons/${y}?view=proTeamSchedules_wl`);
  for (const t of sc?.settings?.proTeams || []) for (const [sp, arr] of Object.entries(t.proGamesByScoringPeriod || {})) for (const x of arr) R.sch[sp + '|' + t.id] = x.date;
  window.__R = R; window.__Rlog.push('done box ' + R.box.length + ' tot ' + R.tot.length + ' tx ' + R.tx.length + ' pts ' + Object.keys(R.pts).length);
})();
await new Promise((r) => setTimeout(r, 40000)); window.__Rlog;
