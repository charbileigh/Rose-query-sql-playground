const $ = (id) => document.getElementById(id);
// Use the release from the script URL, independent of the visitor's page URL.
const release = new URL(document.currentScript.src).search;

function setupThemePicker() {
  const picker = $('theme-picker');
  const root = document.documentElement;
  const radios = [...picker.querySelectorAll('input')];
  const current = radios.find((radio) => radio.value === root.dataset.theme) || radios[0];

  function applyTheme(value) {
    root.dataset.theme = value;
    document.querySelector('meta[name="theme-color"]').content =
      getComputedStyle(root).getPropertyValue('--header').trim();
  }

  current.checked = true;
  applyTheme(current.value);
  picker.addEventListener('change', (event) => {
    applyTheme(event.target.value);
    try {
      localStorage.setItem('rose-query:theme', event.target.value);
    } catch {
      // Keep using the selected theme if the browser blocks saving preferences.
    }
  });

  const closeOutside = (event) => {
    if (picker.open && !picker.contains(event.target)) picker.open = false;
  };
  document.addEventListener('click', closeOutside);
  document.addEventListener('focusin', closeOutside);
  picker.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' || (event.key === 'Enter' && event.target.type === 'radio')) {
      event.preventDefault();
      picker.open = false;
      picker.querySelector('summary').focus();
    }
  });
}
setupThemePicker();

const editor = $('sql');
const starterSql = editor.value;
// A deliberate mistake for the guided example. Matching the primary keys loses four orders.
const joinExample = `SELECT o.id, c.name, o.status
FROM orders AS o
JOIN customers AS c ON o.id = c.id
ORDER BY o.id;`;
let joinButton;
let worker;
let timer;
let busy = true;
let activeChallenge;
let useHintApi = false;
let aiClues = false;
let pendingCheck;
let activeClue;

function editorChanged() {
  clearCheck();
  updateTutorStart();
  if ($('results').hasChildNodes()) {
    $('status').textContent =
      'Showing the previous run. Run the edited query to refresh the results.';
  }
  $('lines').textContent = editor.value
    .split('\n')
    .map((_, i) => i + 1)
    .join('\n');
}
editor.addEventListener('input', editorChanged);
editor.addEventListener('scroll', () => {
  $('lines').scrollTop = editor.scrollTop;
});
editorChanged();
function setBusy(value) {
  busy = value;
  $('run').disabled = value;
  $('reset').disabled = value;
  $('tutor-action').disabled = value;
  $('run').textContent = value ? 'Running…' : '▶  Run query';
}
function renderSchema(tables) {
  const expanded = new Map(
    [...$('schema').querySelectorAll('details')].map((detail) => [
      detail.querySelector('summary').textContent,
      detail.open,
    ]),
  );
  $('schema').replaceChildren();
  tables.forEach((table) => {
    const detail = document.createElement('details');
    detail.open = expanded.get(table.name) ?? ['products', 'customers'].includes(table.name);
    const summary = document.createElement('summary');
    summary.textContent = table.name;
    detail.append(summary);
    table.columns.forEach((c) => {
      const row = document.createElement('div');
      row.className = 'column';
      row.append(document.createTextNode(c[1]));
      const type = document.createElement('span');
      type.textContent = (c[5] ? 'PK · ' : '') + c[2];
      row.append(type);
      detail.append(row);
    });
    const button = document.createElement('button');
    button.className = 'table-action';
    button.textContent = 'Preview table ↗';
    button.onclick = () => {
      if (busy) return;
      editor.value = 'SELECT * FROM "' + table.name.replaceAll('"', '""') + '" LIMIT 50;';
      editorChanged();
      run();
    };
    detail.append(button);
    $('schema').append(detail);
  });
}
function clearResults(message, isError = false) {
  $('results').replaceChildren();
  $('count').textContent = '—';
  $('timing').textContent = '';
  $('status').className = isError ? 'error' : '';
  $('status').textContent = message;
}

function engineUnavailable() {
  clearTimeout(timer);
  worker.terminate();
  setBusy(true);
  $('run').textContent = 'Run query';
  $('engine').textContent = 'Engine unavailable';
  clearResults('SQLite could not start. Refresh the page to try again.', true);
}

function boot(afterTimeout = false) {
  worker = new Worker('worker.js' + release);
  worker.onerror = engineUnavailable;
  worker.onmessage = ({ data }) => {
    if (data.type === 'unavailable') return engineUnavailable();
    clearTimeout(timer);
    setBusy(false);
    if (data.schema) renderSchema(data.schema);
    if (data.type === 'ready') {
      $('engine').textContent = 'SQLite · Ready';
      if (afterTimeout) {
        clearResults(
          'Query stopped after 8 seconds. The sample database was restored. Edit your query and try again.',
          true,
        );
      } else if (editor.value === starterSql) {
        run();
      } else {
        clearResults('Ready. Run your query to see the results.');
      }
    } else if (data.type === 'reset') {
      clearResults('Sample database restored. Run a query to explore.');
    } else if (data.type === 'error') {
      const warning = data.completed
        ? ' Earlier statements in this run may already have applied.'
        : '';
      clearResults(data.message + warning, true);
    } else {
      renderResults(data);
    }
  };
}

function run() {
  if (busy) return;
  if (!editor.value.trim()) return clearResults('Write a query first.');
  setBusy(true);
  clearResults('Running your query…');
  worker.postMessage({ type: 'run', sql: editor.value });
  timer = setTimeout(() => {
    worker.terminate();
    $('engine').textContent = 'Restoring SQLite…';
    clearResults('Query stopped after 8 seconds. Restoring the sample database…', true);
    // Never overwrite or automatically re-run a learner's SQL after a timeout.
    boot(true);
  }, 8000);
}

function rowCount(n) {
  return n === 1 ? '1 row' : n + ' rows';
}

function renderResults(data) {
  if (!data.completed) return clearResults('Write a query first.');
  $('results').replaceChildren();
  $('status').className = '';
  let total = 0;
  data.results.forEach((r, i) => {
    total += r.rows;
    if (data.results.length > 1) {
      const label = document.createElement('div');
      label.textContent = 'Result ' + (i + 1);
      label.style.padding = '10px 18px';
      $('results').append(label);
    }
    const table = document.createElement('table');
    const head = table.createTHead().insertRow();
    r.columns.forEach((c) => {
      const th = document.createElement('th');
      th.scope = 'col';
      th.textContent = c;
      head.append(th);
    });
    const body = table.createTBody();
    r.values.forEach((row) => {
      const tr = body.insertRow();
      row.forEach((value) => {
        const td = tr.insertCell();
        td.textContent =
          value === null ? 'NULL' : value instanceof Uint8Array ? '[binary data]' : String(value);
        if (value === null) td.className = 'null';
      });
    });
    $('results').append(table);
  });
  $('count').textContent = rowCount(total);
  $('timing').textContent = data.ms + ' ms';
  $('status').textContent = data.results.length
    ? 'Query completed. ' +
      (data.results.some((r) => r.rows > 500) ? 'Showing the first 500 rows per result.' : '')
    : 'Statement completed. ' + rowCount(data.modified) + ' changed.';
}
$('run').onclick = run;
$('reset').onclick = () => {
  if (confirm('Restore all sample data? Changes made in this tab will be lost.')) {
    setBusy(true);
    worker.postMessage({ type: 'reset' });
  }
};
editor.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
    e.preventDefault();
    run();
  }
  if (e.key === 'Tab') {
    e.preventDefault();
    const start = editor.selectionStart;
    editor.setRangeText('  ', start, editor.selectionEnd, 'end');
    editorChanged();
  }
});

function clearCheck() {
  if (activeClue) {
    activeClue.request.abort();
    clearTimeout(activeClue.timer);
    activeClue = null;
  }
  $('extra-clue').open = false;
  $('extra-clue').hidden = true;
  $('clue-text').textContent = '';
  if (pendingCheck) {
    clearTimeout(pendingCheck.timer);
    pendingCheck.worker.terminate();
    pendingCheck.request.abort();
    pendingCheck = null;
  }
  $('check').disabled = false;
  $('feedback').textContent = '';
  $('feedback').className = '';
}

function feedback(message, kind) {
  $('feedback').className = kind;
  $('feedback').textContent = message;
}

function tutorMode(label, description) {
  $('tutor-mode').textContent = label;
  $('tutor-help').textContent = description;
}

function canTryJoin() {
  const sql = editor.value;
  return joinButton && (!sql.trim() || sql === starterSql || sql === joinExample);
}

function updateTutorStart() {
  if (activeChallenge || !$('challenges').childElementCount) return;
  const demo = canTryJoin();
  const action = demo ? 'Try a JOIN' : 'Choose a challenge';
  if ($('tutor-action').textContent === action) return;
  $('tutor-message').textContent = demo
    ? 'An order and a customer can both have ID 1. Does that mean the customer placed that order?'
    : 'Pick a challenge, then choose “Show hint”. Your draft stays in the editor.';
  $('tutor-action').textContent = action;
  $('tutor-action').hidden = false;
  $('tutor-action').disabled = busy;
}

$('tutor-action').onclick = () => {
  if (!canTryJoin()) {
    const first = $('challenges').querySelector('button');
    first.focus();
    first.scrollIntoView({ block: 'center' });
    return;
  }
  $('tutor-info').open = false;
  joinButton.click();
  editor.value = joinExample;
  editorChanged();
  run();
  checkAnswer();
  // Keep the feedback visible without opening the phone keyboard.
  $('tutor-info').querySelector('summary').focus({ preventScroll: true });
};

async function getHint(challenge, outcome, signal, extra = false) {
  const local = {
    hint: extra ? challenge.clues[outcome] : challenge.feedback[outcome],
    source: 'rules',
  };
  if (!useHintApi || (extra && !aiClues)) return local;
  try {
    // Never send the learner's SQL, result rows or database to the hint API.
    const body = { challenge_id: challenge.id, outcome };
    if (extra) body.mode = 'clue';
    const response = await fetch('api/hint', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal,
    });
    if (response.ok) {
      const { hint, source } = await response.json();
      if (typeof hint === 'string' && hint.trim() && ['rules', 'openai'].includes(source)) {
        return { hint, source };
      }
    }
  } catch {
    // A cancelled or unavailable service must not interrupt practice.
  }
  return local;
}

$('extra-clue').ontoggle = async () => {
  const clue = activeClue;
  // Closing and reopening the same clue must not make another paid request.
  if (!clue || !$('extra-clue').open || $('clue-text').textContent) return;
  $('clue-text').textContent = 'Getting a clue…';
  clue.timer = setTimeout(() => clue.request.abort(), 8000);
  const result = await getHint(clue.challenge, clue.outcome, clue.request.signal, true);
  clearTimeout(clue.timer);
  if (activeClue !== clue) return;
  let label = aiClues ? 'Practice clue · AI unavailable' : 'Practice clue';
  if (result.source === 'openai') {
    label = 'AI clue · OpenAI';
    tutorMode('OpenAI active', 'AI clues use the task and the type of mistake. Your SQL and results stay in this tab.');
  } else if (aiClues) {
    tutorMode('AI unavailable', 'A built-in clue is ready instead. You can try AI again after your next check.');
  }
  $('clue-label').textContent = label;
  $('clue-text').textContent = result.hint;
};

function checkAnswer() {
  clearCheck();
  const challenge = activeChallenge;
  const attempt = editor.value.trim();
  if (!attempt) return feedback('Write a SELECT query to check your answer.', 'retry');

  const check = { worker: new Worker('check.js' + release), request: new AbortController() };
  pendingCheck = check;
  $('check').disabled = true;
  feedback('Checking your answer…', 'pending');

  function finish(message, kind = 'retry', outcome) {
    // Input or challenge changes invalidate both the worker and the hint response.
    if (pendingCheck !== check) return;
    clearCheck();
    feedback(message, kind);
    if (challenge.clues?.[outcome]) {
      activeClue = { challenge, outcome, request: new AbortController() };
      $('clue-label').textContent = aiClues ? 'Ask AI for another clue' : 'Get another clue';
      $('extra-clue').hidden = false;
    }
  }

  check.timer = setTimeout(
    () => finish('Check stopped after 8 seconds. Try a simpler query.'),
    8000,
  );
  check.worker.onerror = () => finish('Unable to start the checker. Please try again.');
  check.worker.onmessage = async ({ data }) => {
    if (pendingCheck !== check) return;
    clearTimeout(check.timer);
    check.worker.terminate();
    if (data.error) {
      const tip = data.error.startsWith('no such column')
        ? '. Check the column names in the database explorer.'
        : '';
      return finish(data.error + tip);
    }
    if (data.outcome === 'match') {
      return finish(
        'All ' + rowCount(data.expected) + ' match the expected result for this sample.',
        'match',
      );
    }
    const summary =
      data.outcome === 'too_many' || data.outcome === 'too_few'
        ? 'Your query returned ' + rowCount(data.actual) + '. Expected ' + data.expected + '. '
        : '';
    check.timer = setTimeout(() => check.request.abort(), 2500);
    const { hint } = await getHint(challenge, data.outcome, check.request.signal);
    finish(summary + hint, 'retry', data.outcome);
  };
  check.worker.postMessage({ attempt, reference: challenge.sql, ordered: challenge.ordered });
}

function selectChallenge(challenge, selected) {
  clearCheck();
  activeChallenge = challenge;
  $('tutor-start').hidden = Boolean(challenge);
  updateTutorStart();
  document.querySelectorAll('.challenge').forEach((button) => {
    button.classList.toggle('active', button === selected);
    button.setAttribute('aria-pressed', String(button === selected));
  });
  $('review').hidden = $('exercise').hidden = !challenge;
  if (!challenge) return;
  const label = challenge.id + ' · ' + challenge.topic;
  $('review-title').textContent = 'Challenge ' + label;
  $('review-task').textContent = challenge.task;
  $('difficulty').textContent = label;
  $('exercise-title').textContent = challenge.title;
  $('hint-text').hidden = true;
  $('hint-text').textContent = challenge.hint;
  $('hint').textContent = 'Show hint';
  $('hint').setAttribute('aria-expanded', 'false');
  if (window.matchMedia('(max-width: 1100px)').matches) {
    $('tutor').scrollIntoView({ block: 'start' });
  }
}

async function loadChallenges() {
  tutorMode('Loading…', 'Fetching the practice challenges and hints.');
  $('tutor-message').textContent = 'Loading practice challenges…';
  $('challenges').replaceChildren();
  const request = new AbortController();
  const timeout = setTimeout(() => request.abort(), 8000);
  try {
    const response = await fetch('challenges.json' + release, {
      signal: request.signal,
      cache: 'no-cache',
    });
    if (!response.ok) throw new Error('Could not load challenges');
    const catalogue = await response.json();
    if (!Array.isArray(catalogue.challenges) || !catalogue.challenges.length) {
      throw new Error('No practice challenges found');
    }
    useHintApi = catalogue.useHintApi === true;
    aiClues = useHintApi && catalogue.aiClues === true;
    if (aiClues) {
      tutorMode('OpenAI configured', 'Check a challenge first. If the results differ, choose “Ask AI for another clue”. Your SQL and results stay in this tab.');
    } else {
      tutorMode('Written hints', useHintApi
        ? 'OpenAI is not configured on this server. You can still check answers and get two written hints.'
        : 'Pick a challenge and choose “Show hint” whenever you get stuck. Check your answer for more feedback. These hints are written in advance.');
    }
    const buttons = document.createDocumentFragment();
    for (const challenge of catalogue.challenges) {
      const button = document.createElement('button');
      button.className = 'challenge';
      button.setAttribute('aria-pressed', 'false');
      const number = document.createElement('b');
      number.textContent = challenge.id;
      const text = document.createElement('span');
      text.textContent = challenge.title;
      const small = document.createElement('small');
      small.textContent = challenge.topic;
      text.append(small);
      button.append(number, text);
      button.onclick = () => selectChallenge(challenge, button);
      if (challenge.id === '03') joinButton = button;
      buttons.append(button);
    }
    $('challenges').replaceChildren(buttons);
    updateTutorStart();
  } catch {
    joinButton = null;
    $('tutor-action').hidden = true;
    tutorMode('Tutor unavailable', 'Retrying keeps your SQL and your changes to the sample shop.');
    $('tutor-message').textContent = 'Hints could not load. You can still run SQL below.';
    $('challenges').textContent = 'Select “Retry hints” above the editor to reload the challenges.';
    const retry = document.createElement('button');
    retry.className = 'secondary';
    retry.textContent = 'Retry hints';
    retry.onclick = () => {
      retry.remove();
      loadChallenges();
    };
    $('tutor-start').append(retry);
  } finally {
    clearTimeout(timeout);
  }
}

$('check').onclick = checkAnswer;
$('exit-practice').onclick = () => {
  selectChallenge(null);
  editor.focus();
};
$('solution').onclick = () => {
  editor.value = activeChallenge.sql;
  editorChanged();
  editor.focus();
};
$('hint').onclick = () => {
  $('hint-text').hidden = !$('hint-text').hidden;
  $('hint').setAttribute('aria-expanded', String(!$('hint-text').hidden));
  $('hint').textContent = $('hint-text').hidden ? 'Show hint' : 'Hide hint';
};
loadChallenges();
boot();
