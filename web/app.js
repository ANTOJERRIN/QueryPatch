'use strict';

const form = document.querySelector('#repair-form');
const fields = ['schema', 'intent', 'sql', 'error'];
const exampleButton = document.querySelector('#example');
const clearButton = document.querySelector('#clear');
const runButton = document.querySelector('#run');
const runLabel = document.querySelector('#run-label');
const mode = document.querySelector('#mode');
const resultPanel = document.querySelector('#results');
const empty = document.querySelector('#empty');
const emptyMessage = document.querySelector('#empty-message');
const resultCode = document.querySelector('#result-code');
const sqlText = document.querySelector('#sql-text');
const copyButton = document.querySelector('#copy');
const feedback = document.querySelector('#feedback');
const feedbackTitle = document.querySelector('#feedback-title');
const feedbackText = document.querySelector('#feedback-text');
const verification = document.querySelector('#verification');
let configuration;
let running = false;
let currentSql = '';

if (/Mac|iPhone|iPad/.test(navigator.platform)) {
  document.querySelector('#modifier').textContent = '⌘';
}

function showMessage(title, message, state = '') {
  feedback.dataset.state = state;
  feedbackTitle.textContent = title;
  feedbackText.textContent = message;
}

function resetResult(message = 'Your repaired query will appear here.') {
  currentSql = '';
  sqlText.replaceChildren();
  copyButton.hidden = true;
  copyButton.textContent = 'Copy SQL';
  resultCode.hidden = true;
  empty.hidden = false;
  emptyMessage.textContent = message;
  verification.hidden = true;
  showMessage('Explanation', 'See what changed and how the repair was verified.');
}

function useExample({ focus = true } = {}) {
  for (const name of fields) form.elements[name].value = configuration.example[name];
  document.querySelector('#error-details').open = false;
  resetResult();
  if (focus) form.elements.schema.focus();
}

function setRunning(active) {
  running = active;
  runButton.disabled = active;
  clearButton.disabled = active;
  exampleButton.disabled = active;
  for (const name of fields) form.elements[name].readOnly = active;
  resultPanel.setAttribute('aria-busy', String(active));
  runLabel.textContent = active ? 'Repairing…' : 'Repair query';
}

function highlightSql(sql) {
  const tokenPattern = /'(?:''|[^'])*'|"(?:""|[^"])*"|--[^\n]*|\/\*[\s\S]*?\*\/|\b(SELECT|FROM|WHERE|ORDER BY|GROUP BY|UNION ALL|UNION|AND|OR|WITH|AS|JOIN|ON|IS|NULL|IN|DISTINCT|LIMIT|HAVING|NOT|ASC|DESC)\b|\b\d+(?:\.\d+)?\b/gi;
  let previous = 0;
  for (const match of sql.matchAll(tokenPattern)) {
    const [value, keyword] = match;
    sqlText.append(sql.slice(previous, match.index));
    const token = document.createElement('span');
    if (keyword) token.className = 'sql-keyword';
    else if (value.startsWith("'")) token.className = 'sql-string';
    else if (/^\d/.test(value)) token.className = 'sql-number';
    token.textContent = value;
    sqlText.append(token);
    previous = match.index + value.length;
  }
  sqlText.append(sql.slice(previous));
}

function showAnswer({ answer, source, verification: check }) {
  if (answer.status === 'needs_clarification') {
    resetResult('The model needs more information.');
    showMessage('Clarification needed', answer.explanation);
    return;
  }

  currentSql = answer.corrected_sql;
  highlightSql(currentSql);
  resultCode.hidden = false;
  empty.hidden = true;
  copyButton.hidden = false;
  showMessage('Explanation', answer.explanation);
  if (check === 'fixtures_passed') {
    verification.textContent = 'Recorded Adaption output · Passed the example fixtures';
  } else if (source === 'recorded') {
    verification.textContent = 'Recorded Adaption output · Unverified';
  } else {
    verification.textContent = 'Model suggestion · Results unverified';
  }
  verification.hidden = false;
}

exampleButton.addEventListener('click', () => useExample());

clearButton.addEventListener('click', () => {
  form.reset();
  document.querySelector('#error-details').open = false;
  resetResult();
  form.elements.schema.focus();
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!configuration || running) return;

  const request = Object.fromEntries(fields.map(name => [name, form.elements[name].value]));
  resetResult('Checking your query…');
  setRunning(true);
  try {
    const response = await fetch('/api/repair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(request),
    });
    const payload = await response.json();
    if (!response.ok) {
      resetResult();
      showMessage('Repair unavailable', payload.error, 'error');
    } else {
      showAnswer(payload);
    }
  } catch {
    resetResult();
    showMessage('Connection interrupted', 'The workbench could not reach the repair server. Try again.', 'error');
  } finally {
    setRunning(false);
    if (window.matchMedia('(max-width: 780px)').matches) {
      resultPanel.scrollIntoView({ block: 'start' });
    }
  }
});

document.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey) && !runButton.disabled) {
    event.preventDefault();
    form.requestSubmit();
  }
});

copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(currentSql);
    copyButton.textContent = 'Copied';
  } catch {
    const range = document.createRange();
    range.selectNodeContents(sqlText);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    copyButton.textContent = 'SQL selected';
  }
});

async function initialize() {
  try {
    const response = await fetch('/api/workbench');
    if (!response.ok) throw new Error('Workbench unavailable');
    configuration = await response.json();
    mode.textContent = configuration.mode === 'model' ? 'Local model' : 'Example mode';
    if (configuration.mode === 'example') useExample({ focus: false });
    exampleButton.disabled = false;
    runButton.disabled = false;
  } catch {
    mode.textContent = 'Offline';
    showMessage('Workbench unavailable', 'Refresh this page once the repair server is running.', 'error');
  }
}

initialize();

const reportInput = document.querySelector('#report-file');
const reportMessage = document.querySelector('#report-message');
const reportSummary = document.querySelector('#report-summary');

reportInput.addEventListener('change', async () => {
  const file = reportInput.files[0];
  reportSummary.hidden = true;
  reportSummary.replaceChildren();
  reportMessage.textContent = '';
  if (!file) return;

  try {
    if (file.size > 256_000) throw new Error('The report exceeds 256 KB.');
    const report = JSON.parse(await file.text());
    if (reportInput.files[0] !== file) return;
    const statuses = { open: 'Open', tested: 'Tested', applied: 'Applied' };
    if (!Object.hasOwn(statuses, report?.status) || typeof report.changed !== 'boolean'
        || !Array.isArray(report.remaining) || !report.checks) {
      throw new Error('Choose a QueryPatch source repair report.');
    }

    const entries = [
      ['Status', statuses[report.status]],
      ['Source file', report.file ?? 'Unavailable'],
      ['Source edited', report.changed ? 'Yes' : 'No'],
      ['SQLite check', report.checks.sqlite ?? 'Not run'],
      ['Project tests', report.checks.tests?.exit_code === 0
        ? 'Passed' : report.checks.tests ? 'Failed' : 'Not run'],
      ['Suggested SQL', report.repair?.corrected_sql],
      ['Explanation', report.repair?.explanation],
      ['Open issues', report.remaining.join('\n') || 'None reported'],
    ];
    for (const [label, value] of entries) {
      if (value == null) continue;
      const term = document.createElement('dt');
      const description = document.createElement('dd');
      term.textContent = label;
      description.textContent = value;
      reportSummary.append(term, description);
    }
    reportSummary.hidden = false;
    reportMessage.textContent = 'Report loaded locally.';
  } catch (error) {
    if (reportInput.files[0] === file) reportMessage.textContent = error.message;
  }
});
