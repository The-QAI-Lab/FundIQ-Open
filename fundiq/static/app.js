/* FundIQ UI — vanilla JS, no build step. All server/web text is inserted via textContent (never innerHTML). */
const $ = (s, r = document) => r.querySelector(s);
const app = $('#app');
const state = { view: 'matches', profile: 'lab', kind: '', saved: false, researchers: [], lab: null };

function h(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (v === true) e.setAttribute(k, '');
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  for (const c of kids.flat()) if (c != null && c !== false) e.append(c.nodeType ? c : document.createTextNode(c));
  return e;
}

async function api(path, opts = {}) {
  const token = localStorage.getItem('fundiq_token');
  const res = await fetch('/api' + path, {
    ...opts,
    headers: { 'Content-Type': 'application/json', ...(token ? { 'X-FundIQ-Token': token } : {}), ...(opts.headers || {}) },
    body: opts.body && typeof opts.body !== 'string' && !(opts.body instanceof Blob) ? JSON.stringify(opts.body) : opts.body,
  });
  if (res.status === 401) {
    const t = prompt('This FundIQ server needs an access token:');
    if (t) { localStorage.setItem('fundiq_token', t); return api(path, opts); }
  }
  if (!res.ok) {
    let msg = res.statusText;
    try { const j = await res.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch {}
    throw new Error(msg);
  }
  return res.json();
}

function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toast._t); toast._t = setTimeout(() => (t.hidden = true), 3200);
}
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message); } };
const split = (s) => (s || '').split(',').map((x) => x.trim()).filter(Boolean);
const join = (a) => (a || []).join(', ');

function checks(opts, selected) {
  const boxes = opts.map(([v, l]) => ({ v, el: h('input', { type: 'checkbox', style: 'width:auto', checked: (selected || []).includes(v) }) , l }));
  const el = h('div', { class: 'checks' }, boxes.map((b) => h('label', { class: 'chk' }, b.el, b.l)));
  return { el, values: () => boxes.filter((b) => b.el.checked).map((b) => b.v) };
}
const EXPERIENCE = [['research_experience', 'Research experience'], ['work_experience', 'Work experience'], ['internship', 'Internship'], ['leadership', 'Leadership'], ['community_service', 'Community service'], ['teaching', 'Teaching']];
const R_MATERIALS = [['cv', 'CV / résumé'], ['personal_statement', 'Personal statement / essay'], ['research_statement', 'Research plan'], ['recommendation_letters', 'Recommendation letters'], ['transcripts', 'Transcripts'], ['writing_sample', 'Writing sample'], ['portfolio', 'Portfolio'], ['proposal_draft', 'Proposal draft'], ['test_scores', 'Test scores']];
const L_MATERIALS = [['sam_registration', 'SAM.gov / UEI registration'], ['preliminary_data', 'Preliminary data'], ['budget', 'Budget'], ['letters_of_support', 'Letters of support'], ['data_management_plan', 'Data management plan'], ['irb_approval', 'IRB approval'], ['institutional_signoff', 'Institutional sign-off'], ['cost_share', 'Cost share']];

/* ---------- modal ---------- */
function openModal(...kids) { const m = $('#modal'); m.replaceChildren(...kids.flat()); m.showModal(); return m; }
const closeModal = () => $('#modal').close();

/* ---------- navigation ---------- */
$('#nav').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  state.view = b.dataset.view;
  document.querySelectorAll('#nav button').forEach((x) => x.classList.toggle('active', x === b));
  render();
});
async function loadProfiles() {
  [state.lab, state.researchers, state.docCounts] = await Promise.all([api('/lab'), api('/researchers'), api('/documents/summary')]);
}
async function render() {
  await loadProfiles();
  app.replaceChildren();
  if (state.view === 'matches') await viewMatches();
  else if (state.view === 'profiles') viewProfiles();
  else await viewSettings();
}

/* ---------- matches ---------- */
const KINDS = [['', 'All'], ['grant', 'Grants'], ['fellowship', 'Fellowships'], ['scholarship', 'Scholarships'], ['school', '🎓 My school']];
const scoreColor = (s) => (s >= 65 ? 'var(--ok)' : s >= 40 ? 'var(--warn)' : 'var(--muted)');
const STATUS = ['saved', 'preparing', 'submitted', 'awarded', 'declined', 'passed'];

async function viewMatches() {
  const hasProfile = state.lab.name || state.lab.research_areas.length || state.researchers.length;
  const opts = [h('option', { value: 'lab' }, `Whole lab${state.lab.name ? ' — ' + state.lab.name : ''}`),
    ...state.researchers.map((r) => h('option', { value: 'r:' + r.id }, r.name || 'Unnamed researcher'))];
  const sel = h('select', { onchange: (e) => { state.profile = e.target.value; render(); } }, opts);
  sel.value = state.profile;

  app.append(
    h('h1', {}, 'Your funding matches'),
    h('div', { class: 'muted' }, 'Ranked by fit with your profiles. Every score shows its reasons.'),
    h('div', { class: 'bar' },
      h('span', { class: 'muted' }, 'Matching for'), sel,
      h('span', { class: 'spacer' }),
      h('button', { class: 'ghost', onclick: guard(insightsModal) }, '📊 Who funds this?'),
      h('button', { class: 'ghost', onclick: guard(addOpportunityModal) }, '+ Add'),
      h('button', { class: 'primary', onclick: guard(doSync) }, '↻ Find new funding')),
    h('div', { class: 'bar' },
      KINDS.map(([k, label]) => h('button', { class: 'chip' + (!state.saved && state.kind === k ? ' on' : ''), onclick: () => { state.kind = k; state.saved = false; render(); } }, label)),
      h('button', { class: 'chip' + (state.saved ? ' on' : ''), onclick: () => { state.saved = true; render(); } }, '★ Saved')));

  if (!hasProfile && !state.saved) {
    app.append(h('div', { class: 'empty' },
      h('h2', {}, 'Start by describing your lab'),
      h('div', { class: 'muted' }, 'FundIQ matches grants, fellowships and scholarships to who you are. Three quick steps:'),
      h('div', { class: 'steps' },
        h('div', {}, h('b', {}, '1 · Lab profile'), h('div', { class: 'muted' }, 'Research areas, keywords, institution.')),
        h('div', {}, h('b', {}, '2 · Researchers'), h('div', { class: 'muted' }, 'Add yourself and your team.')),
        h('div', {}, h('b', {}, '3 · Find funding'), h('div', { class: 'muted' }, 'Pull in live opportunities.'))),
      h('p', {}, h('button', { class: 'primary', onclick: () => document.querySelector('[data-view=profiles]').click() }, 'Build my profile'), ' ',
        h('button', { class: 'ghost', onclick: guard(async () => { await api('/demo', { method: 'POST' }); toast('Demo loaded — explore, then remove it in Settings'); render(); }) }, 'Or try it with demo data'))));
    return;
  }

  let items;
  if (state.kind === 'school' && !state.saved && !(await api('/schools')).length) {
    app.append(h('div', { class: 'empty' }, h('h2', {}, 'Find funding from your school'), h('div', { class: 'muted' }, 'Add your school email (you@school.edu) to your researcher or lab profile and FundIQ will look through your school’s own scholarship, fellowship and grant pages.')));
    return;
  }
  if (state.saved) items = (await api('/tracker')).map((o) => ({ ...o, reasons: [], cautions: [], score: null }));
  else items = await api(`/matches?profile=${encodeURIComponent(state.profile)}${state.kind ? '&kind=' + state.kind : ''}`);

  if (!items.length) {
    app.append(h('div', { class: 'empty' }, h('h2', {}, state.saved ? 'Nothing saved yet' : 'No matches yet'),
      h('div', { class: 'muted' }, state.saved ? 'Save opportunities to track them here.' : 'Press “Find new funding” to pull in opportunities based on your profile.')));
    return;
  }
  items.forEach((o) => app.append(oppCard(o)));
}

function oppCard(o) {
  const fmt = (n) => (n == null ? null : '$' + Number(n).toLocaleString());
  const amount = o.amount_min || o.amount_max ? [fmt(o.amount_min), fmt(o.amount_max)].filter(Boolean).join(' – ') : null;
  const meta = [
    h('span', { class: 'tag' }, o.kind), o.funder && h('span', {}, o.funder), amount && h('span', {}, amount),
    o.deadline && h('span', {}, 'Due ' + o.deadline),
    o.days_left != null && o.days_left <= 30 && h('span', { class: 'pill soon' }, o.days_left + ' days left'),
    !o.deadline && o.deadline_note && h('span', {}, o.deadline_note),
    o.verify && h('span', { class: 'pill verify' }, 'verify details at source'),
  ];
  const tr = o.track;
  const actions = [
    tr
      ? h('select', { onchange: guard(async (e) => { await api('/tracker/' + o.id, { method: 'PUT', body: { status: e.target.value, note: tr.note || '' } }); toast('Updated'); }) },
        STATUS.map((s) => h('option', { value: s, selected: s === tr.status }, s[0].toUpperCase() + s.slice(1))))
      : h('button', { class: 'ghost', onclick: guard(async () => { await api('/tracker/' + o.id, { method: 'PUT', body: { status: 'saved' } }); toast('Saved'); render(); }) }, '★ Save'),
    h('button', { class: 'ghost', onclick: guard(() => prepModal(o)) }, '📅 Prep plan'),
    h('button', { class: 'ghost', onclick: () => askThoth(o) }, '𓅞 Ask Thoth'),
    o.url && h('a', { href: o.url, target: '_blank', rel: 'noopener noreferrer' }, 'Official page ↗'),
    tr && h('button', { class: 'ghost', onclick: guard(async () => { await api('/tracker/' + o.id, { method: 'DELETE' }); render(); }) }, 'Remove'),
  ];
  const VERDICT = { apply: ['✅', 'v-apply'], consider: ['👍', 'v-consider'], long_shot: ['🎯', 'v-long'], low: ['·', 'v-low'], ineligible: ['⛔', 'v-bad'] };
  const reqs = o.requirements || [];
  const open = reqs.filter((r) => r.status !== 'met').length;
  const gaps = reqs.length ? h('details', { class: 'gaps' },
    h('summary', {}, open ? `What you’re missing (${open} of ${reqs.length})` : `You meet all ${reqs.length} identified requirements ✓`,
      o.readiness != null && h('span', { class: 'ready' }, h('span', { class: 'bar-fill', style: `width:${o.readiness}%` }), h('b', {}, ` ${o.readiness}% ready`))),
    reqs.map((r) => h('div', { class: 'req ' + r.status },
      h('span', { class: 'mark' }, r.status === 'met' ? '✓' : r.status === 'missing' ? '✗' : '?'),
      h('div', {}, h('b', {}, r.label), r.detail && h('span', { class: 'muted' }, ' — ' + r.detail), r.advice && h('div', { class: 'muted' }, '→ ' + r.advice)))),
    h('div', { class: 'muted', style: 'font-size:12.5px;margin-top:6px' }, 'Checklist extracted from the listing — confirm every requirement on the official page.')) : null;
  const why = [...(o.reasons || []).map((r) => h('li', {}, r)), ...(o.cautions || []).map((r) => h('li', { class: 'c' }, r))];
  const body = h('div', {}, h('h3', {}, o.title), h('div', { class: 'meta' }, meta),
    o.summary && h('p', { class: 'muted', style: 'margin:8px 0 0' }, o.summary.slice(0, 260) + (o.summary.length > 260 ? '…' : '')),
    o.verdict && h('div', { class: 'verdict ' + VERDICT[o.verdict][1] }, VERDICT[o.verdict][0] + ' ' + o.verdict_label, o.note && h('span', { class: 'muted' }, ' · ' + o.note)),
    why.length ? h('ul', { class: 'why' }, why) : null, gaps, h('div', { class: 'actions' }, actions));
  const score = o.score == null ? null
    : h('div', { class: 'score', style: `--p:${o.score};--c:${scoreColor(o.score)}`, 'data-v': Math.round(o.score), title: 'Fit score (topic + eligibility)' });
  return h('div', { class: 'card opp' }, body, score);
}

async function schoolSearch(profile) {
  toast('🎓 Looking through your school’s funding pages…');
  try {
    const r = await api('/sync/school?profile=' + encodeURIComponent(profile), { method: 'POST' });
    toast(r.found ? `Found ${r.found} school opportunities (${r.added} new)` : 'No public funding pages found on your school site — try a Brave Search key in Settings');
  } catch (e) { toast(e.message); }
}

async function doSync() {
  toast('Searching sources…');
  const r = await api('/sync', { method: 'POST' });
  const g = r.grants_gov;
  toast(`Added ${r.catalog.added + g.added} · updated ${r.catalog.updated + g.updated}${g.errors.length ? ' · ' + g.errors[0] : ''}`);
  render();
}

const PSTAT = { late: ['Start now — behind', 'v-bad'], tight: ['Start this week', 'v-long'], on_track: ['On track', 'v-apply'], long_term: ['Long-term', 'v-low'],
  not_feasible: ['Not feasible by deadline', 'v-bad'], no_deadline: ['Plan ahead', 'v-low'] };
async function prepModal(o) {
  const pf = encodeURIComponent(state.profile);
  const p = await api(`/prep/${o.id}?profile=${pf}`);
  const S = p.summary;
  const list = h('div', {});
  const out = h('div', { class: 'card', hidden: true, style: 'white-space:pre-wrap;margin:12px 0 0' });
  const fmt = (d) => (d ? new Date(d + 'T00:00:00').toLocaleDateString(undefined, { month: 'short', day: 'numeric' }) : '—');
  p.tasks.forEach((t) => list.append(h('div', { class: 'req' },
    h('div', { style: 'flex:1' }, h('b', {}, t.label), t.unknown && h('span', { class: 'muted' }, ' (not in your profile yet)'),
      h('div', { class: 'muted' }, t.start_by ? `Start ${fmt(t.start_by)} → due ${fmt(t.due_by)} · about ${t.lead_days} days` : `About ${t.lead_days} days`),
      t.advice && h('div', { class: 'muted' }, '→ ' + t.advice),
      h('div', { class: 'actions' },
        h('span', { class: 'pill ' + PSTAT[t.status][1] }, PSTAT[t.status][0]),
        t.has_outline && h('button', { class: 'ghost', onclick: guard(async () => {
          out.hidden = false; out.textContent = 'Thoth is outlining…';
          const r = await api(`/prep/${o.id}/outline?profile=${pf}`, { method: 'POST', body: { key: t.key } });
          out.textContent = t.label + (r.mode === 'template' ? ' — template (connect an LLM in Settings for a tailored outline)' : ' — outline by Thoth') + '\n\n' + r.text;
        }) }, '𓅞 Outline'),
        t.can_mark_done && h('button', { class: 'ghost', onclick: guard(async () => { await api(`/prep/${o.id}/done?profile=${pf}`, { method: 'POST', body: { key: t.key } }); toast('Marked done — saved to your profile'); closeModal(); render(); }) }, '✓ I have this'))))));
  const ms = h('div', { class: 'muted', style: 'margin-top:10px' }, p.milestones.filter((m) => m.due_by).map((m) => `${fmt(m.due_by)} · ${m.label}`).join('   |   '));
  const dl = guard(async () => {
    const tok = localStorage.getItem('fundiq_token');
    const res = await fetch(`/api/prep/${o.id}/calendar.ics?profile=${pf}`, { headers: tok ? { 'X-FundIQ-Token': tok } : {} });
    const url = URL.createObjectURL(await res.blob()); const a = h('a', { href: url, download: 'fundiq-prep-plan.ics' }); document.body.append(a); a.click(); a.remove();
  });
  openModal(h('h2', {}, '📅 Prep plan'), h('div', {}, h('b', {}, p.opportunity.title)),
    h('div', { class: 'verdict ' + (S.not_feasible.length ? 'v-bad' : S.start_today ? 'v-long' : 'v-apply') }, S.message),
    h('div', { class: 'muted', style: 'margin-top:8px' }, [S.deadline && `Deadline ${S.deadline}`, S.days_left != null && `${S.days_left} days left`, `${S.tasks} item(s) to prepare`, `Readiness ${p.readiness ?? 'n/a'}%`].filter(Boolean).join(' · ')),
    p.tasks.length ? list : h('p', {}, 'Nothing missing from the identified requirements — review the official page and submit with a buffer.'), ms, out,
    h('div', { class: 'bar' }, p.milestones.some((m) => m.due_by) && h('button', { class: 'ghost', onclick: dl }, '⬇ Add to calendar (.ics)'), h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: closeModal }, 'Close')));
}

async function insightsModal() {
  const d = await api('/insights/funded?profile=' + encodeURIComponent(state.profile));
  const usd = (n) => (n == null ? 'n/a' : '$' + Number(n).toLocaleString());
  openModal(h('h2', {}, 'Who funds work like yours?'),
    h('p', { class: 'muted', style: 'margin-top:0' }, `From NIH RePORTER (awarded projects, last 3 years) for “${d.query.join(', ')}”. These are funded projects, not open calls — use them to pick the right institute and mechanism.`),
    h('div', { class: 'grid2' },
      h('div', {}, h('b', {}, 'Top institutes'), d.institutes.map((i) => h('div', { class: 'kv' }, h('span', {}, `${i.abbr} — ${i.name}`), h('span', { class: 'muted' }, i.projects + ' projects')))),
      h('div', {}, h('b', {}, 'Common mechanisms'), d.mechanisms.map((i) => h('div', { class: 'kv' }, h('code', {}, i.code), h('span', { class: 'muted' }, i.projects + ' projects'))),
        h('div', { class: 'muted', style: 'margin-top:8px' }, 'Median award: ' + usd(d.median_award)))),
    h('h2', { style: 'margin-top:16px' }, 'Example funded projects'),
    d.examples.map((e) => h('div', { class: 'person' }, h('a', { href: e.url, target: '_blank', rel: 'noopener noreferrer' }, e.title), h('div', { class: 'muted' }, `${e.org} · ${e.institute} ${e.mechanism} · FY${e.year} · ${usd(e.amount)}`))),
    h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: closeModal }, 'Close')));
}

function field(label, input, hint) { return h('div', {}, h('label', {}, label, hint ? h('small', {}, ' — ' + hint) : null), input); }

function addOpportunityModal() {
  const f = { title: h('input'), funder: h('input'), kind: h('select', {}, ['grant', 'fellowship', 'scholarship', 'prize', 'other'].map((k) => h('option', { value: k }, k))),
    deadline: h('input', { type: 'date' }), url: h('input', { type: 'url', placeholder: 'https://' }), description: h('textarea', { placeholder: 'Paste the funder page text here' }) };
  const fill = guard(async () => {
    if (!f.description.value.trim()) return toast('Paste some text first');
    toast('Thoth is reading…');
    const o = await api('/opportunities/extract', { method: 'POST', body: { text: f.description.value, url: f.url.value } });
    f.title.value = o.title || ''; f.funder.value = o.funder || ''; f.kind.value = o.kind || 'grant'; f.deadline.value = o.deadline || '';
    toast('Filled — review before saving');
  });
  const save = guard(async () => {
    if (!f.title.value.trim()) return toast('Title is required');
    await api('/opportunities', { method: 'POST', body: { title: f.title.value, funder: f.funder.value, kind: f.kind.value, deadline: f.deadline.value || null, url: f.url.value, description: f.description.value } });
    closeModal(); render();
  });
  openModal(h('h2', {}, 'Add an opportunity'),
    h('div', { class: 'grid2' }, field('Title', f.title), field('Funder', f.funder), field('Type', f.kind), field('Deadline', f.deadline),
      h('div', { class: 'full' }, field('Link', f.url)), h('div', { class: 'full' }, field('Details', f.description, 'optional but improves matching'))),
    h('div', { class: 'bar' }, h('button', { class: 'ghost', onclick: fill }, '𓅞 Fill with Thoth'), h('span', { class: 'spacer' }),
      h('button', { class: 'ghost', onclick: closeModal }, 'Cancel'), h('button', { class: 'primary', onclick: save }, 'Add')));
}

/* ---------- profiles ---------- */
function viewProfiles() {
  const L = state.lab;
  const f = {
    name: h('input', { value: L.name }), institution: h('input', { value: L.institution }),
    org_type: h('select', {}, ['university', 'nonprofit', 'company', 'government', 'independent'].map((k) => h('option', { value: k, selected: k === L.org_type }, k))),
    country: h('input', { value: L.country, maxlength: 2, placeholder: 'US' }),
    mission: h('textarea', {}, L.mission), areas: h('input', { value: join(L.research_areas), placeholder: 'quantum sensing, sports biomechanics' }),
    keywords: h('input', { value: join(L.keywords) }), methods: h('input', { value: join(L.methods) }),
    funders: h('input', { value: join(L.preferred_funders), placeholder: 'NSF, NIH, DOE' }),
    min: h('input', { type: 'number', value: L.min_amount ?? '' }), max: h('input', { type: 'number', value: L.max_amount ?? '' }),
    flags: h('input', { value: join(L.eligibility_flags), placeholder: 'R1, HBCU, EPSCoR, 501c3' }),
    email: h('input', { type: 'email', value: L.contact_email, placeholder: 'pi@school.edu' }),
    pubs: h('input', { type: 'number', min: 0, value: L.publications || 0 }),
    mats: checks(L_MATERIALS, L.materials_ready),
  };
  const save = guard(async () => {
    await api('/lab', { method: 'PUT', body: { name: f.name.value, institution: f.institution.value, org_type: f.org_type.value, country: f.country.value.toUpperCase(),
      mission: f.mission.value, research_areas: split(f.areas.value), keywords: split(f.keywords.value), methods: split(f.methods.value),
      preferred_funders: split(f.funders.value), min_amount: f.min.value ? +f.min.value : null, max_amount: f.max.value ? +f.max.value : null,
      eligibility_flags: split(f.flags.value), state: L.state, contact_email: f.email.value.trim(), publications: +f.pubs.value || 0, materials_ready: f.mats.values() } });
    toast('Lab profile saved');
    if (/\.(edu|ac\.[a-z]{2}|edu\.[a-z]{2})$/i.test(f.email.value.trim())) schoolSearch('lab');
  });
  const people = state.researchers.map((r) => h('div', { class: 'person row' },
    h('div', {}, h('b', {}, r.name || 'Unnamed'), h('div', { class: 'muted' }, [r.career_stage.replace('_', ' '), r.field_of_study, r.institution].filter(Boolean).join(' · '))),
    h('div', { class: 'row-actions' }, h('button', { class: 'ghost', onclick: () => documentsModal('r:' + r.id, r.name || 'Researcher') }, docLabel('r:' + r.id)),
      h('button', { class: 'ghost', onclick: () => researcherModal(r) }, 'Edit'))));

  app.append(h('h1', {}, 'Profiles'), h('div', { class: 'muted' }, 'The more specific you are, the better the matches. Comma-separate lists.'),
    h('div', { class: 'card', style: 'margin-top:18px' }, h('h2', {}, 'Lab profile'),
      h('div', { class: 'grid2' }, field('Lab name', f.name), field('Institution', f.institution), field('Organization type', f.org_type), field('Country (2-letter)', f.country),
        h('div', { class: 'full' }, field('Mission', f.mission, 'what your lab does, in a few sentences')),
        h('div', { class: 'full' }, field('Research areas', f.areas)), field('Keywords', f.keywords), field('Methods', f.methods),
        field('Preferred funders', f.funders), field('Eligibility flags', f.flags, 'R1, HBCU, MSI, EPSCoR…'),
        field('Typical award — min ($)', f.min), field('Typical award — max ($)', f.max),
        field('Lab publications', f.pubs, 'track record you can cite'), h('div', { class: 'full' }, field('Materials you already have', f.mats.el, 'so FundIQ can show what a grant would still need from you')),
        h('div', { class: 'full' }, field('Lab / PI email', f.email, 'optional — a .edu address unlocks your institution’s own funding; only the domain is used'))),
      h('div', { class: 'bar' }, h('button', { class: 'ghost', onclick: () => documentsModal('lab', L.name || 'Lab') }, docLabel('lab')), h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: save }, 'Save lab profile'))),
    h('div', { class: 'card' }, h('div', { class: 'row' }, h('h2', {}, 'Researchers'), h('button', { class: 'ghost', onclick: () => researcherModal() }, '+ Add researcher')),
      people.length ? people : h('div', { class: 'muted' }, 'No researchers yet. Add yourself to unlock fellowship and scholarship matches.')));
}

function researcherModal(r) {
  const R = r || { name: '', career_stage: 'phd', field_of_study: '', degree_goal: '', institution: '', country: 'US', citizenship: [], research_interests: [], keywords: [], bio: '', self_identified: [], gpa: null };
  const stages = ['undergraduate', 'masters', 'phd', 'postdoc', 'early_faculty', 'faculty', 'staff'];
  const f = {
    name: h('input', { value: R.name }), stage: h('select', {}, stages.map((s) => h('option', { value: s, selected: s === R.career_stage }, s.replace('_', ' ')))),
    field: h('input', { value: R.field_of_study }), inst: h('input', { value: R.institution }),
    cit: h('input', { value: join(R.citizenship), placeholder: 'US' }), interests: h('input', { value: join(R.research_interests) }),
    kw: h('input', { value: join(R.keywords) }), bio: h('textarea', {}, R.bio),
    email: h('input', { type: 'email', value: R.email || '', placeholder: 'you@school.edu' }),
    gpa: h('input', { type: 'number', step: '0.01', min: 0, max: 4.5, value: R.gpa ?? '' }), pubs: h('input', { type: 'number', min: 0, value: R.publications || 0 }),
    yrs: h('input', { type: 'number', step: '0.5', min: 0, value: R.years_experience || 0 }),
    exp: checks(EXPERIENCE, R.experience), mats: checks(R_MATERIALS, R.materials_ready),
    self: h('input', { value: join(R.self_identified), placeholder: 'first-generation, veteran, women in STEM' }),
  };
  const save = guard(async () => {
    const body = { ...R, name: f.name.value, career_stage: f.stage.value, field_of_study: f.field.value, institution: f.inst.value, citizenship: split(f.cit.value),
      research_interests: split(f.interests.value), keywords: split(f.kw.value), bio: f.bio.value, self_identified: split(f.self.value), email: f.email.value.trim(), gpa: f.gpa.value ? +f.gpa.value : null, publications: +f.pubs.value || 0, years_experience: +f.yrs.value || 0, experience: f.exp.values(), materials_ready: f.mats.values() };
    const saved = await api(r ? '/researchers/' + r.id : '/researchers', { method: r ? 'PUT' : 'POST', body });
    closeModal(); render();
    if (/\.(edu|ac\.[a-z]{2}|edu\.[a-z]{2})$/i.test(body.email)) schoolSearch('r:' + saved.id);
  });
  const del = guard(async () => { if (confirm('Remove this researcher?')) { await api('/researchers/' + r.id, { method: 'DELETE' }); closeModal(); render(); } });
  openModal(h('h2', {}, r ? 'Edit researcher' : 'Add researcher'),
    h('div', { class: 'grid2' }, field('Name', f.name), field('Career stage', f.stage), field('Field of study', f.field), field('Institution', f.inst),
      field('Citizenship', f.cit, 'country codes, optional'), field('Research interests', f.interests),
      h('div', { class: 'full' }, field('School email', f.email, 'optional — a .edu address shows scholarships & funding from your school; only the domain is used')),
      field('GPA', f.gpa, 'optional'), field('Publications', f.pubs), field('Years of experience', f.yrs),
      h('div', { class: 'full' }, field('Experience', f.exp.el)), h('div', { class: 'full' }, field('Materials you already have', f.mats.el, 'powers the “what you’re missing” checklist')),
      field('Keywords', f.kw), field('Background', f.self, 'optional; only used to surface programs you may qualify for'),
      h('div', { class: 'full' }, field('Short bio', f.bio))),
    h('div', { class: 'bar' }, r && h('button', { class: 'ghost danger', onclick: del }, 'Remove'), h('span', { class: 'spacer' }),
      h('button', { class: 'ghost', onclick: closeModal }, 'Cancel'), h('button', { class: 'primary', onclick: save }, 'Save')));
}


/* ---------- documents & links (statements, essays, letters, preprints) ---------- */
const docLabel = (owner) => '📎 Documents' + (state.docCounts?.[owner] ? ` (${state.docCounts[owner]})` : '');
const fmtSize = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : n > 1024 ? Math.round(n / 1024) + ' KB' : n + ' B');

async function downloadDoc(d) {
  const token = localStorage.getItem('fundiq_token');
  const res = await fetch(`/api/documents/${d.id}/download`, { headers: token ? { 'X-FundIQ-Token': token } : {} });
  if (!res.ok) throw new Error('Could not download that file');
  const url = URL.createObjectURL(await res.blob());
  const a = h('a', { href: url, download: d.filename || d.title }); document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

async function documentsModal(owner, name) {
  let changed = false;
  const box = h('div');
  const finish = () => { closeModal(); if (changed) render(); };

  async function paint(open) {
    const data = await api('/documents?owner=' + encodeURIComponent(owner));
    const files = data.kinds.filter((k) => !k.link), links = data.kinds.filter((k) => k.link);
    const kindSel = (list) => h('select', {}, list.map((k) => h('option', { value: k.key }, k.label)));
    const after = async (msg) => { changed = true; toast(msg); await paint(open); };

    const items = data.items.map((d) => h('div', { class: 'doc' },
      h('div', { class: 'doc-main' },
        h('div', {}, h('span', { class: 'pill soon-ish' }, d.kind_label), ' ',
          d.url ? h('a', { href: d.url, target: '_blank', rel: 'noopener noreferrer' }, d.title) : h('b', {}, d.title)),
        h('div', { class: 'muted small' }, d.url
          ? [d.meta.authors, d.meta.year, d.meta.venue].filter(Boolean).join(' · ') || d.url
          : [d.filename || 'pasted text', fmtSize(d.size), d.text_chars ? `${d.text_chars.toLocaleString()} characters read` : 'no text read'].join(' · '),
        d.meta.note ? h('div', { class: 'warnnote' }, d.meta.note) : null)),
      h('div', { class: 'doc-actions' },
        d.has_file && h('button', { class: 'ghost', onclick: guard(() => downloadDoc(d)) }, 'Download'),
        h('button', { class: 'ghost danger', onclick: guard(async () => { if (confirm('Delete “' + d.title + '”?')) { await api('/documents/' + d.id, { method: 'DELETE' }); await after('Deleted'); } }) }, 'Delete'))));

    // --- add: upload a file
    const upKind = kindSel(files), upTitle = h('input', { placeholder: 'Title (optional)' });
    const upFile = h('input', { type: 'file', accept: data.limits.types.join(','), style: 'width:auto' });
    const doUpload = guard(async () => {
      const file = upFile.files[0]; if (!file) throw new Error('Choose a file first');
      const q = new URLSearchParams({ owner, kind: upKind.value, filename: file.name, title: upTitle.value });
      const d = await api('/documents/file?' + q, { method: 'POST', body: file, headers: { 'Content-Type': 'application/octet-stream' } });
      await after(d.meta.note ? 'Saved — ' + d.meta.note : 'Uploaded — your fit scores now use it');
    });
    // --- add: paste text
    const ptKind = kindSel(files), ptTitle = h('input', { placeholder: 'Title (optional)' }), ptText = h('textarea', { placeholder: 'Paste your statement, essay or draft here…', style: 'min-height:140px' });
    const doPaste = guard(async () => {
      await api('/documents/text', { method: 'POST', body: { owner, kind: ptKind.value, title: ptTitle.value, text: ptText.value } });
      await after('Saved — your fit scores now use it');
    });
    // --- add: link to a preprint / journal article
    const lkKind = kindSel(links), lkUrl = h('input', { placeholder: 'https://arxiv.org/abs/…  or  https://doi.org/10.…' }), lkTitle = h('input', { placeholder: 'Title' }),
      lkAuth = h('input', { placeholder: 'Authors (optional)' }), lkYear = h('input', { placeholder: 'Year', style: 'max-width:90px' }), lkVenue = h('input', { placeholder: 'Journal / server (optional)' }),
      lkAbs = h('textarea', { placeholder: 'Abstract (optional — helps matching)', style: 'min-height:90px' });
    const fetchInfo = guard(async () => {
      const r = await api('/documents/lookup', { method: 'POST', body: { url: lkUrl.value } });
      if (!r.found) { toast('Couldn’t auto-fill that link — type the title instead (only arXiv and DOI links can be looked up).'); return; }
      lkKind.value = r.kind; lkTitle.value = r.title || ''; lkAuth.value = r.authors || ''; lkYear.value = r.year || ''; lkVenue.value = r.venue || ''; lkAbs.value = r.abstract || '';
      toast('Filled in from ' + (r.venue === 'arXiv' ? 'arXiv' : 'Crossref') + ' — check it, then add');
    });
    const doLink = guard(async () => {
      await api('/documents/link', { method: 'POST', body: { owner, kind: lkKind.value, url: lkUrl.value, title: lkTitle.value, abstract: lkAbs.value, authors: lkAuth.value, year: lkYear.value, venue: lkVenue.value } });
      await after('Link added — counted as a publication');
    });

    const panel = (id, summary, ...kids) => h('details', { class: 'addpanel', open: open === id || undefined, ontoggle: (e) => { if (e.target.open) open = id; } },
      h('summary', {}, summary), h('div', { class: 'addbody' }, ...kids));

    box.replaceChildren(
      h('div', { class: 'privacy' }, '🔒 Stays on this computer. FundIQ reads the text here to improve your matches and the checklist; nothing is uploaded or sent anywhere. Recommendation letters are counted, never read.'),
      data.counts_toward.length ? h('div', { class: 'toward' }, h('b', {}, 'Counts toward: '), data.counts_toward.map((c) => h('span', { class: 'pill ok-pill' }, c.count > 1 ? `${c.label} ×${c.count}` : c.label))) : h('div', { class: 'muted' }, 'Nothing added yet. Add a statement, essay, letter or a link to a paper and it will count toward your checklist and fit score.'),
      h('div', { class: 'docs' }, items.length ? items : null),
      panel('up', '⬆ Upload a file (PDF, DOCX, TXT, MD · up to ' + data.limits.max_mb + ' MB)', h('div', { class: 'grid2' }, field('Type', upKind), field('Title', upTitle)), upFile,
        h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: doUpload }, 'Upload'))),
      panel('paste', '📝 Paste text', h('div', { class: 'grid2' }, field('Type', ptKind), field('Title', ptTitle)), ptText,
        h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: doPaste }, 'Save text'))),
      panel('link', '🔗 Add a link to a preprint or journal article', field('Link', lkUrl), h('div', { class: 'bar', style: 'margin:8px 0' }, h('button', { class: 'ghost', onclick: fetchInfo }, 'Fetch details'), h('span', { class: 'muted small' }, 'arXiv and DOI links only')),
        h('div', { class: 'grid2' }, field('Type', lkKind), field('Title', lkTitle), field('Authors', lkAuth), h('div', { class: 'row', style: 'gap:8px;align-items:flex-end' }, field('Year', lkYear), field('Journal / server', lkVenue))),
        field('Abstract', lkAbs), h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: doLink }, 'Add link'))));
  }

  openModal(h('h2', {}, '📎 Documents & links — ' + name), box, h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: finish }, 'Done')));
  $('#modal').addEventListener('close', () => { if (changed) render(); }, { once: true });
  await paint('up');
}

/* ---------- settings ---------- */
async function viewSettings() {
  const [llm, keys, health, schoolUrls, refresh, demo] = await Promise.all([api('/settings/llm'), api('/settings/keys'), api('/health'), api('/settings/school-urls'), api('/settings/school-refresh'), api('/demo')]);
  const su = h('textarea', { placeholder: 'https://financialaid.yourschool.edu/scholarships\nhttps://gradschool.yourschool.edu/funding' }, schoolUrls.join('\n'));
  const f = {
    provider: h('select', {}, [['none', 'Off (heuristic mode)'], ['ollama', 'Ollama (local)'], ['openai_compatible', 'OpenAI-compatible server (vLLM, LM Studio, llama.cpp…)'], ['agent_webhook', 'My own agent (webhook)']]
      .map(([v, l]) => h('option', { value: v, selected: v === llm.provider }, l))),
    url: h('input', { value: llm.base_url }), model: h('input', { value: llm.model }),
    key: h('input', { type: 'password', placeholder: llm.api_key_set ? '•••••• saved — leave blank to keep' : 'optional bearer token', autocomplete: 'off' }),
  };
  const result = h('div', { class: 'muted' });
  const saveLLM = guard(async () => {
    await api('/settings/llm', { method: 'PUT', body: { provider: f.provider.value, base_url: f.url.value, model: f.model.value, api_key: f.key.value, timeout_s: llm.timeout_s } });
    toast('Thoth connection saved');
  });
  const test = guard(async () => {
    await saveLLM(); result.textContent = 'Testing…';
    const r = await api('/settings/llm/test', { method: 'POST' });
    result.textContent = r.ok ? `✓ Connected — ${r.model} replied in ${r.latency_ms} ms` : '✗ ' + r.error;
  });
  const nk = { name: h('input', { placeholder: 'MY_SERVICE_API_KEY' }), value: h('input', { type: 'password', placeholder: 'key value', autocomplete: 'off' }) };
  const addKey = guard(async () => { await api('/settings/keys', { method: 'PUT', body: { name: nk.name.value, value: nk.value.value } }); toast('Key saved'); render(); });
  const keyRows = keys.map((k) => h('div', { class: 'kv' },
    h('div', {}, h('code', {}, k.name), h('div', { class: 'muted' }, k.description)),
    h('div', { class: 'row' }, h('span', { class: 'muted' }, k.set ? (k.from_env ? 'set via environment' : k.preview) : 'not set'),
      k.set && !k.from_env && h('button', { class: 'ghost danger', onclick: guard(async () => { await api('/settings/keys/' + k.name, { method: 'DELETE' }); render(); }) }, 'Remove'))));

  app.append(h('h1', {}, 'Settings'),
    h('div', { class: 'card', style: 'margin-top:18px' }, h('h2', {}, '𓅞 Thoth — connect your own LLM'),
      h('p', { class: 'muted', style: 'margin-top:0' }, 'FundIQ never sends your profiles to a cloud model unless you point Thoth at one. Run Ollama, vLLM or your own agent on your server and enter its address.'),
      h('div', { class: 'grid2' }, h('div', { class: 'full' }, field('Provider', f.provider)),
        field('Server address', f.url, 'e.g. http://my-server:11434 or http://gpu-box:8000/v1'), field('Model name', f.model), h('div', { class: 'full' }, field('API token', f.key, 'stored locally, never shown again'))),
      h('div', { class: 'bar' }, result, h('span', { class: 'spacer' }), h('button', { class: 'ghost', onclick: test }, 'Save & test'), h('button', { class: 'primary', onclick: saveLLM }, 'Save'))),
    h('div', { class: 'card' }, h('h2', {}, 'Data-source API keys'),
      h('p', { class: 'muted', style: 'margin-top:0' }, 'Keys strengthen discovery. Grants.gov works without one; a Simpler.Grants.gov key adds award sizes and richer text. You can also set keys as environment variables.'),
      keyRows, h('div', { class: 'bar' }, h('div', { style: 'flex:1;min-width:180px' }, nk.name), h('div', { style: 'flex:1;min-width:180px' }, nk.value), h('button', { class: 'primary', onclick: addKey }, 'Add key'))),
    h('div', { class: 'card' }, h('h2', {}, '🎓 School funding pages'),
      h('p', { class: 'muted', style: 'margin-top:0' }, 'FundIQ checks common funding pages on your school’s domain automatically. Some schools block automated access; paste your school’s scholarship, fellowship or research-funding page links here (one per line) and they’ll be used as starting points.'),
      su,
      h('label', { style: 'display:flex;gap:8px;align-items:center;margin-top:12px;font-weight:400' },
        h('input', { type: 'checkbox', style: 'width:auto', checked: refresh.enabled, onchange: guard(async (e) => { await api('/settings/school-refresh', { method: 'PUT', body: { enabled: e.target.checked } }); toast(e.target.checked ? 'Weekly school refresh on' : 'Weekly school refresh off'); }) }),
        'Refresh my school’s funding pages every week while FundIQ is running'),
      h('div', { class: 'muted', style: 'font-size:13px;margin-top:4px' }, refresh.schools.length ? refresh.schools.map((d) => d + (refresh.last[d] ? ' · last ' + refresh.last[d].slice(0, 10) : ' · not yet')).join('  ·  ') : 'Add a school email to a profile to enable this.'),
      h('div', { class: 'bar' }, h('span', { class: 'spacer' }), h('button', { class: 'primary', onclick: guard(async () => { await api('/settings/school-urls', { method: 'PUT', body: su.value.split('\n') }); toast('Saved — run “Find new funding”'); }) }, 'Save pages'))),
    demo.active && h('div', { class: 'card' }, h('h2', {}, 'Demo data'),
      h('p', { class: 'muted', style: 'margin-top:0' }, 'You are viewing fictional demo data ([Demo] opportunities, a demo lab and three demo researchers).'),
      h('div', { class: 'bar' }, h('button', { class: 'ghost danger', onclick: guard(async () => { await api('/demo', { method: 'DELETE' }); toast('Demo data removed'); render(); }) }, 'Remove demo data'))),
    h('div', { class: 'card' }, h('h2', {}, 'About'),
      h('div', { class: 'muted' }, `FundIQ v${health.version} · assistant: ${health.assistant} · licensed under QAI-NC-26 (non-commercial, no AI training or reverse engineering). `,
        h('a', { href: 'https://github.com/The-QAI-Lab/FundIQ-Open', target: '_blank', rel: 'noopener noreferrer' }, 'Source & docs'), '. Access token: ', health.auth_required ? 'required' : 'off (local only)')));
}

/* ---------- light / dark mode ---------- */
// Default follows your system; the button overrides it and remembers your choice on this device.
const systemDark = window.matchMedia('(prefers-color-scheme: dark)');
const currentTheme = () => document.documentElement.dataset.theme || (systemDark.matches ? 'dark' : 'light');
function paintThemeButton() {
  const dark = currentTheme() === 'dark';
  $('#themeBtn').textContent = dark ? '☀️' : '🌙';
  $('#themeBtn').title = dark ? 'Switch to light mode' : 'Switch to dark mode';
}
$('#themeBtn').onclick = () => {
  const next = currentTheme() === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('fundiq_theme', next); } catch { /* private mode: still switches for this visit */ }
  paintThemeButton();
};
systemDark.addEventListener('change', paintThemeButton);
paintThemeButton();

/* ---------- Thoth drawer ---------- */
const drawer = $('#thoth'), log = $('#thothLog');
let thothOpp = null;
function say(cls, text) { const m = h('div', { class: 'msg ' + cls }, text); log.append(m); log.scrollTop = log.scrollHeight; return m; }
function openThoth() { drawer.hidden = false; $('#thothInput').focus(); if (!log.children.length) say('t', 'Hi, I’m Thoth. Ask me about your matches, eligibility, or how to approach an application. Use “Ask Thoth” on any card for a tailored assessment.'); }
$('#thothBtn').onclick = openThoth;
$('#thothClose').onclick = () => (drawer.hidden = true);
async function askThoth(o) {
  thothOpp = o; openThoth(); say('u', `Assess my fit for: ${o.title}`);
  const wait = say('t', 'Thinking…');
  try { const r = await api(`/thoth/explain/${o.id}?profile=${encodeURIComponent(state.profile)}`); wait.textContent = r.text; $('#thothMode').textContent = r.mode === 'llm' ? r.model : 'heuristic mode'; }
  catch (e) { wait.textContent = e.message; }
}
$('#thothForm').addEventListener('submit', async (e) => {
  e.preventDefault(); const i = $('#thothInput'); const msg = i.value.trim(); if (!msg) return; i.value = '';
  say('u', msg); const wait = say('t', 'Thinking…');
  try { const r = await api('/thoth/chat', { method: 'POST', body: { message: msg, profile: state.profile, opportunity_id: thothOpp ? thothOpp.id : null } }); wait.textContent = r.text; $('#thothMode').textContent = r.model; }
  catch (err) { wait.textContent = err.message; }
});

render().catch((e) => toast(e.message));
