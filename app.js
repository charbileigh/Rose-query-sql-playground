const $ = (id) => document.getElementById(id);
const editor = $('sql');
const starterSql = editor.value;
let worker;
let timer;
let busy = true;
const challenges = [
  {
    title: 'Find your favourites',
    level: '01 · SELECT + WHERE',
    task: 'Return the name and price of all Stationery products priced below R100. Sort by price, lowest first.',
    hint: "Use WHERE category = 'Stationery' AND price < 100, then ORDER BY price.",
    sql: "SELECT name, price\nFROM products\nWHERE category = 'Stationery' AND price < 100\nORDER BY price;",
  },
  {
    title: 'Meet the customers',
    level: '02 · Filtering',
    task: 'Find the names of customers from Cape Town. Sort their names alphabetically.',
    hint: 'Filter city with WHERE, then use ORDER BY name.',
    sql: "SELECT name\nFROM customers\nWHERE city = 'Cape Town'\nORDER BY name;",
  },
  {
    title: 'Connect the dots',
    level: '03 · JOIN',
    task: 'List each order ID, customer name and order status, sorted by order ID.',
    hint: 'Join orders.customer_id to customers.id. Aliases keep column names clear.',
    sql: 'SELECT o.id, c.name, o.status\nFROM orders AS o\nJOIN customers AS c ON o.customer_id = c.id\nORDER BY o.id;',
  },
  {
    title: 'See the bigger picture',
    level: '04 · GROUP BY',
    task: 'Show the number of products and average price per category. Round the average to two decimal places.',
    hint: 'Use COUNT(*), ROUND(AVG(price), 2) and GROUP BY category.',
    sql: 'SELECT category, COUNT(*) AS product_count,\n       ROUND(AVG(price), 2) AS average_price\nFROM products\nGROUP BY category;',
  },
];
function lines() {
  $('lines').textContent = editor.value
    .split('\n')
    .map((_, i) => i + 1)
    .join('\n');
}
editor.addEventListener('input', lines);
editor.addEventListener('scroll', () => {
  $('lines').scrollTop = editor.scrollTop;
});
lines();
function setBusy(value) {
  busy = value;
  $('run').disabled = value;
  $('reset').disabled = value;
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
      lines();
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
  worker = new Worker('worker.js');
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
    lines();
  }
});
challenges.forEach((c, i) => {
  const button = document.createElement('button');
  button.className = 'challenge';
  const n = document.createElement('b');
  n.textContent = String(i + 1).padStart(2, '0');
  const text = document.createElement('span');
  text.textContent = c.title;
  const small = document.createElement('small');
  small.textContent = c.level.split(' · ')[1];
  text.append(small);
  button.append(n, text);
  button.onclick = () => {
    document.querySelectorAll('.challenge').forEach((b) => b.classList.remove('active'));
    button.classList.add('active');
    $('exercise').hidden = false;
    $('difficulty').textContent = c.level;
    $('exercise-title').textContent = c.title;
    $('task').textContent = c.task;
    $('hint-text').hidden = true;
    $('hint-text').textContent = c.hint;
    $('hint').textContent = 'Show hint';
    $('solution').onclick = () => {
      editor.value = c.sql;
      lines();
      editor.focus();
    };
  };
  $('challenges').append(button);
});
$('hint').onclick = () => {
  $('hint-text').hidden = !$('hint-text').hidden;
  $('hint').textContent = $('hint-text').hidden ? 'Show hint' : 'Hide hint';
};
boot();
