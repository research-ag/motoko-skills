export const meta = {
  name: 'motoko-optimize',
  description: 'Autonomous optimisation run on a Motoko function family: recon, baseline benches, lens ideation, gated experiments, quality pass, report',
  whenToUse: 'After a human wrote charter.md for the topic. Re-run to continue: the ledger carries state between runs.',
  phases: [
    { title: 'Recon', detail: 'code map, other work, tool trust' },
    { title: 'Baseline', detail: 'benches the lenses need, measured on parent and main' },
    { title: 'Ideate', detail: 'one agent per lens, deduplicated against the ledger' },
    { title: 'Experiment', detail: 'one idea at a time on the bench, gate.py decides' },
    { title: 'Quality', detail: 'style, docs, leftovers, code review; re-gate code changes' },
    { title: 'Report', detail: 'tables from JSON, PR body, changelog, state, escalations' },
  ],
}

// args: { work: '/path/to/work-folder', repo: '/path/to/repo', scripts: '/path/to/motoko-optimization-loop/scripts',
//         rounds: 6, date: 'YYYY-MM-DD' }   (scripts can't read the clock, so pass the date)
const W = args.work, R = args.repo, ROUNDS = args.rounds || 6
const ctx = `Work folder: ${W} (charter.md, ledger.md, state.md, escalations.md). Repository: ${R}. Scripts: ${args.scripts} (set PERF_REPO=${R} for them). Date: ${args.date}. Load the motoko-optimization-loop skill first.`

const LENSES = ['prior-art', 'from-scratch', 'small-inputs', 'wasm', 'arithmetic', 'full-result',
  'allocation', 'adversary', 'environment', 'neighbours', 'left-alone', 'other-work']

const IDEAS = {
  type: 'object', required: ['ideas'],
  properties: { ideas: { type: 'array', items: {
    type: 'object', required: ['id', 'title', 'lens', 'evidence', 'gainPct', 'cost'],
    properties: {
      id: { type: 'string' }, title: { type: 'string' }, lens: { type: 'string' },
      evidence: { type: 'string' }, gainPct: { type: 'number' }, heapBytes: { type: 'number' },
      cost: { type: 'string', enum: ['small', 'medium', 'large'] }, newBenchRow: { type: 'string' },
      reopens: { type: 'string', description: 'ledger id this answers, with the new fact' },
    } } } },
}
const OUTCOME = {
  type: 'object', required: ['id', 'status', 'summary'],
  properties: { id: { type: 'string' }, status: { type: 'string', enum: ['kept', 'rejected', 'needs-human', 'broken'] },
    summary: { type: 'string' }, commit: { type: 'string' }, tag: { type: 'string' } },
}

phase('Recon')
const recon = await parallel([
  () => agent(`${ctx}\nMap the code in the charter's scope: every function, its callers, its tests and benches, and how the parts fit. Update the "how it works" part of state.md. Return a 20-line summary.`, { label: 'code map' }),
  () => agent(`${ctx}\nCollect what happened outside this branch since state.md was last updated: collaborators' PRs and commits in the fork, upstream PRs and issues touching the scope, and Slack threads with the collaborators named in the charter (read only). Add every idea or conflict you find to the ledger (status proposed or needs-human). Return a digest.`, { label: 'other work' }),
  () => agent(`${ctx}\nCheck the measurement tools: the ic-mops, moc and PocketIC versions pinned in the charter, their changelogs since, and known issues that affect bench results. Run one bench twice on the same tree, and check that the results agree to 0.05%. Return OK or the problem.`, { label: 'tool trust' }),
])
if (/not ok|problem|mismatch/i.test(recon[2] || '')) {
  log('Tool check failed; stopping before measuring anything.')
  return { stopped: 'tool trust', recon }
}

phase('Baseline')
await agent(`${ctx}\nMake sure the benches cover what the skill's measurement rules require for this scope: realistic records with Nat.compare by default, small sizes, every input shape, adversarial rows, allocations. Add missing bench files or rows in one commit (bench files only), then measure main and the branch head with bench.sh and record the tags in state.md.`, { label: 'benches', agentType: 'perf-experimenter' })

let dry = 0
for (let round = 1; round <= ROUNDS && dry < 2; round++) {
  phase('Ideate')
  const found = (await parallel(LENSES.map(lens => () =>
    agent(`${ctx}\nLens: ${lens}. Round ${round}.`, { label: `lens:${lens}`, agentType: 'perf-lens', schema: IDEAS }))))
    .filter(Boolean).flatMap(r => r.ideas)
  // One agent sees all proposals together: duplicates across lenses, conflicts with the ledger, ranking.
  const ranked = found.length ? await agent(`${ctx}\nThese ideas came from ${LENSES.length} lenses:\n${JSON.stringify(found)}\nMerge duplicates, drop any the ledger already decided (unless "reopens" answers every recorded reason), add the rest to ledger.md as proposed, and return them ranked by expected gain per cost, best first. An idea that needs a new bench row comes after the row exists.`, { label: 'rank', schema: IDEAS }) : { ideas: [] }
  log(`Round ${round}: ${found.length} proposed, ${ranked.ideas.length} new after the ledger`)
  if (!ranked.ideas.length) { dry++; continue }

  phase('Experiment')
  let kept = 0
  // Sequential on purpose: each experiment is gated against the commit before it, and the bench takes at most 2 runs at once.
  for (const idea of ranked.ideas) {
    const out = await agent(`${ctx}\nExperiment: ${idea.id} — ${idea.title}\nLens: ${idea.lens}\nEvidence: ${idea.evidence}\nEstimate: ${idea.gainPct}% / ${idea.heapBytes || 0} B, cost ${idea.cost}.`,
      { label: `try:${idea.id}`, agentType: 'perf-experimenter', schema: OUTCOME })
    if (out && out.status === 'kept') kept++
    log(`${idea.id}: ${out ? out.status : 'agent failed'}${out ? ' — ' + out.summary : ''}`)
  }
  dry = kept ? 0 : dry + 1
}

phase('Quality')
const review = await agent(`${ctx}\nQuality pass over the whole branch.`, { label: 'quality', agentType: 'perf-reviewer' })
await agent(`${ctx}\nThe quality pass reported:\n${review}\nIf any fix changed generated code, measure the head against the commit before the quality pass with bench.sh and gate.py. Revert any single fix that makes a cell worse, and record it in the ledger.`, { label: 're-gate', agentType: 'perf-experimenter' })

phase('Report')
const digest = await agent(`${ctx}\nReport the run.`, { label: 'report', agentType: 'perf-reporter' })
return { digest }
