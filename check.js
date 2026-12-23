// This worker lives for one check. It never receives the editable playground database.
importScripts('vendor/sql-wasm.js', 'seed.js' + location.search);

const singleQuery = 'Check one SELECT query at a time. Use Run query for other SQL.';

function readAnswer(db, sql, expected) {
  // SQLite separates statements, including queries with semicolons inside strings.
  let answer;
  for (const stmt of db.iterateStatements(sql)) {
    const statement = stmt.getSQL().replace(/^(?:\s|;|--[^\n]*(?:\n|$)|\/\*[\s\S]*?\*\/)+/, '');
    if (answer || !/^(select|with)\b/i.test(statement)) throw new Error(singleQuery);
    answer = { width: stmt.getColumnNames().length, rows: 0, values: [] };
    while (stmt.step()) {
      answer.rows++;
      if (answer.rows <= expected.values.length) answer.values.push(stmt.get());
    }
  }
  if (!answer) throw new Error('Write a SELECT query to check your answer.');
  return answer;
}

function compare(answer, expected, ordered) {
  if (answer.width !== expected.columns.length) return 'columns';
  if (answer.rows < expected.values.length) return 'too_few';
  if (answer.rows > expected.values.length) return 'too_many';
  // Compare values, not aliases or SQL text. Sorting keeps duplicate rows.
  const encode = (rows) => rows.map((row) => JSON.stringify(row));
  const actual = encode(answer.values);
  const wanted = encode(expected.values);
  const same = () => actual.every((value, index) => value === wanted[index]);
  if (same()) return 'match';
  actual.sort();
  wanted.sort();
  if (!same()) return 'values';
  return ordered ? 'order' : 'match';
}

onmessage = async ({ data }) => {
  let db;
  try {
    const SQL = await initSqlJs({
      locateFile: () => new URL('vendor/sql-wasm.wasm', location.href).href,
    });
    db = new SQL.Database();
    db.run(SEED);
    db.run('PRAGMA query_only = ON');
    const [expected] = db.exec(data.reference);
    const answer = readAnswer(db, data.attempt, expected);
    postMessage({
      outcome: compare(answer, expected, data.ordered),
      expected: expected.values.length,
      actual: answer.rows,
    });
  } catch (error) {
    postMessage({ error: error.message });
  } finally {
    if (db) db.close();
  }
};
