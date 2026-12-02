/* Agentic AI course visualizations — shared helpers: theme toggle, SVG builder, tween, log, terminal, JSON viewer, SVG buttons, self-quiz */

(function initTheme() {
  let saved = null;
  try { saved = localStorage.getItem('aai-viz-theme'); } catch (e) {}
  if (saved) document.documentElement.setAttribute('data-theme', saved);
})();

function toggleTheme() {
  const root = document.documentElement;
  const current = root.getAttribute('data-theme') ||
    (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  const next = current === 'dark' ? 'light' : 'dark';
  root.setAttribute('data-theme', next);
  try { localStorage.setItem('aai-viz-theme', next); } catch (e) {}
}

const SVGNS = 'http://www.w3.org/2000/svg';
function el(tag, attrs, parent) {
  const node = document.createElementNS(SVGNS, tag);
  for (const k in attrs || {}) {
    if (k === 'text') node.textContent = attrs[k];
    else node.setAttribute(k, attrs[k]);
  }
  if (parent) parent.appendChild(node);
  return node;
}

const PCOLORS = ['var(--p0)', 'var(--p1)', 'var(--p2)', 'var(--p3)', 'var(--p4)', 'var(--p5)'];

const sleep = ms => new Promise(r => setTimeout(r, ms));
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* Animate an SVG element from (x1,y1) to (x2,y2) via transform. */
function tween(node, x1, y1, x2, y2, ms) {
  ms = reducedMotion ? 1 : (ms || 600);
  return new Promise(resolve => {
    const t0 = performance.now();
    function frame(t) {
      const p = Math.min(1, (t - t0) / ms);
      const e = p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2;
      node.setAttribute('transform', `translate(${x1 + (x2 - x1) * e},${y1 + (y2 - y1) * e})`);
      if (p < 1) requestAnimationFrame(frame); else resolve();
    }
    requestAnimationFrame(frame);
  });
}

function logLine(logEl, html, highlight) {
  const d = document.createElement('div');
  d.innerHTML = html;
  if (highlight) d.className = 'hl';
  logEl.prepend(d);
  while (logEl.children.length > 40) logEl.lastChild.remove();
}

/* Terminal helper: appends a "$ prompt cmd" line plus optional output lines, then scrolls down. */
function termRun(termEl, cmd, outLines, isErr) {
  const empty = termEl.querySelector('.term-empty');
  if (empty) empty.remove();
  const cmdLine = document.createElement('div');
  cmdLine.className = 'term-line';
  cmdLine.innerHTML = `<span class="prompt">$</span> <span class="cmd">${cmd}</span>`;
  termEl.appendChild(cmdLine);
  (outLines || []).forEach(line => {
    const d = document.createElement('div');
    d.className = 'term-line ' + (isErr ? 'err' : 'out');
    d.innerHTML = line;
    termEl.appendChild(d);
  });
  while (termEl.children.length > 160) termEl.removeChild(termEl.firstChild);
  termEl.scrollTop = termEl.scrollHeight;
}

/*
 * Self-quiz. questions: [{ q, options: [...], answer: index, explain }]
 */
function renderQuiz(container, questions) {
  const root = typeof container === 'string' ? document.getElementById(container) : container;
  root.classList.add('quiz');
  let answered = 0, correct = 0;
  const score = document.createElement('div');
  score.className = 'quiz-score';

  function updateScore() {
    const done = answered === questions.length;
    score.innerHTML = `<span><b>${correct}</b> / ${questions.length} correct` +
      (done ? ` — ${correct === questions.length ? 'excellent, you’ve got this topic.' :
        correct >= questions.length - 1 ? 'nearly there. Review the explanation you missed.' :
        'revisit the visualization above and try again.'}` : ` · ${questions.length - answered} left`) +
      `</span>`;
    const reset = document.createElement('button');
    reset.textContent = 'Reset quiz';
    reset.onclick = build;
    score.appendChild(reset);
  }

  function build() {
    answered = 0; correct = 0;
    root.innerHTML = '';
    questions.forEach((item, qi) => {
      const box = document.createElement('div');
      box.className = 'q';
      box.innerHTML = `<div class="q-title">${qi + 1}. ${item.q}</div>`;
      const opts = document.createElement('div');
      opts.className = 'q-opts';
      const explain = document.createElement('div');
      explain.className = 'q-explain';
      item.options.forEach((text, oi) => {
        const b = document.createElement('button');
        b.className = 'q-opt';
        b.innerHTML = `<span class="k">${String.fromCharCode(65 + oi)}</span><span>${text}</span>`;
        b.onclick = () => {
          const buttons = opts.querySelectorAll('button');
          buttons.forEach(x => x.disabled = true);
          buttons[item.answer].classList.add('correct');
          const ok = oi === item.answer;
          if (!ok) b.classList.add('wrong');
          answered++; if (ok) correct++;
          explain.innerHTML = `<b>${ok ? 'Correct.' : 'Not quite.'}</b> ${item.explain}`;
          explain.classList.add('show');
          updateScore();
        };
        opts.appendChild(b);
      });
      box.appendChild(opts);
      box.appendChild(explain);
      root.appendChild(box);
    });
    root.appendChild(score);
    updateScore();
  }
  build();
}

/* Module 1 additions — HTML escaping, a coloured JSON viewer for .code panels, and keyboard-operable SVG buttons. */
function esc(s) {
  return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
}

/* Pretty-prints obj as HTML for a <pre class="code">: keys in --p3, string values in --p2. */
function jsonHtml(obj) {
  return esc(JSON.stringify(obj, null, 2))
    .replace(/(&quot;[^&\n]*?&quot;)(\s*:)/g, '<span class="kw">$1</span>$2')
    .replace(/(:\s*)(&quot;[^\n]*?&quot;)(,?)$/gm, '$1<span class="st">$2</span>$3');
}

/* Makes an SVG group behave like a button: role, tab stop, label, click plus Enter/Space. */
function svgButton(node, label, onActivate) {
  node.setAttribute('role', 'button');
  node.setAttribute('tabindex', '0');
  node.setAttribute('aria-label', label);
  node.addEventListener('click', onActivate);
  node.addEventListener('keydown', e => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onActivate(e); }
  });
  return node;
}

/* Module 2 additions — number formatting for token counts and costs. */
function fmt(n, dp) {
  return Number(n).toLocaleString('en-GB', { minimumFractionDigits: dp || 0, maximumFractionDigits: dp || 0 });
}

/* Programme map: the outline's teaching order by day (outline revised again on 30 Nov 2026).
   Module numbers now follow the teaching order: M04 is durable workflows (Day 2), M07 fine-tuning (Day 3).
   Rows are [id, short name, focus, hours], copied from the outline's programme design. */
const PROGRAMME = [
  { day: 'Day 1 · 4 hrs', theme: 'Agents, Context and Memory', goal: 'Service Desk Agent with memory',
    mods: [['M01', 'Code-based agents', 'ADK, benchmark set', '1.5 h'],
           ['M02', 'Context & memory', 'Budget, Memory Bank', '2.5 h']] },
  { day: 'Day 2 · 8 hrs', theme: 'Knowledge, Workflows & MCP', goal: 'Grounded, durable agent on governed MCP',
    mods: [['M03', 'Agentic RAG', 'Routing, self-check', '2.5 h'],
           ['M04', 'Durable workflows', 'LangGraph, interrupts', '2 h'],
           ['M05', 'MCP foundations', 'Prebuilt servers, risk', '1.5 h'],
           ['M06', 'Custom MCP server', 'FastMCP, secured', '2 h']] },
  { day: 'Day 3 · 8 hrs', theme: 'Tuning, Specialists and Evaluation', goal: 'Tuned incident team with baseline scorecard',
    mods: [['M07', 'Fine-tuning', 'Gemini on Vertex AI', '2 h'],
           ['M08', 'Specialist agents', 'Scoped toolsets, A2A', '2 h'],
           ['M09', 'Multi-agent & HITL', 'Supervisor, approvals', '2 h'],
           ['M10', 'Evaluation', 'Harness, LLM judge', '2 h']] },
  { day: 'Day 4 · 8 hrs', theme: 'Secure, Operate and Ship', goal: 'Deployed copilot behind an eval gate',
    mods: [['M11', 'Security & governance', 'Guardrails, red-team', '2 h'],
           ['M12', 'Observability & cost', 'Traces, cost per ticket', '2 h'],
           ['M13', 'Deploy & AgentOps', 'Agent Engine, CI gate', '2.5 h'],
           ['W/FR', 'Wrap-up & review', 'Roadmap, Formative Review', '1.5 h']] },
];

/* renderProgramme(container, current, built): draws the four days in teaching order, marks the
   `current` module (e.g. 'M02') and links each module in `built` (those with a visualizations folder). */
function renderProgramme(container, current, built) {
  const root = typeof container === 'string' ? document.getElementById(container) : container;
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  root.classList.add('progmap');
  root.innerHTML = PROGRAMME.map(d =>
    `<section class="day"><h3>${esc(d.day)}<small>${esc(d.theme)}</small></h3><ol>` +
    d.mods.map(([id, name, focus, hrs]) => {
      const label = `${esc(name)}<small>${esc(focus)}</small>`;
      const here = id === current;
      const body = here ? `<span aria-current="page">${label}</span>`
        : (built || []).includes(id) ? `<a href="../module-${id.slice(1)}/index.html">${label}</a>`
        : `<span>${label}</span>`;
      return `<li${here ? ' class="here"' : ''}><span class="m">${esc(id)}</span>${body}<span class="h">${hrs}</span></li>`;
    }).join('') +
    `</ol><p class="goal">→ ${esc(d.goal)}</p></section>`).join('');
}

/* Module 8 additions — segmented-choice binding. Buttons inside `root` carry data-v; clicking one sets
   aria-pressed on it (and clears its siblings), then calls onChange(value, button). Returns a setter. */
function segBind(root, onChange) {
  root = typeof root === 'string' ? document.getElementById(root) : root;
  const btns = [...root.querySelectorAll('button[data-v]')];
  const set = (v, silent) => {
    btns.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === String(v))));
    if (!silent) onChange(v, btns.find(b => b.dataset.v === String(v)));
  };
  btns.forEach(b => b.addEventListener('click', () => set(b.dataset.v)));
  return set;
}
