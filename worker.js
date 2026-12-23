importScripts('vendor/sql-wasm.js', 'seed.js' + location.search);
let SQL, db;
function reset() {
  if (db) db.close();
  db = new SQL.Database();
  db.run(SEED);
}
function schema() {
  return (
    db
      .exec(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
      )[0]
      ?.values.map(([name]) => ({
        name,
        columns:
          db.exec('PRAGMA table_info("' + name.replaceAll('"', '""') + '")')[0]?.values || [],
      })) || []
  );
}
const ready = initSqlJs({ locateFile: () => new URL('vendor/sql-wasm.wasm', location.href).href })
  .then((s) => {
    SQL = s;
    reset();
    postMessage({ type: 'ready', schema: schema() });
  })
  .catch(() => postMessage({ type: 'unavailable' }));

// changes() carries the last write forward across later DDL and empty input.
// Take a delta on this connection so the count only describes this run.
function totalChanges() {
  return db.exec('SELECT total_changes()')[0].values[0][0];
}

onmessage = async ({ data }) => {
  await ready;
  if (!db) return;
  let completed = 0;
  try {
    if (data.type === 'reset') {
      reset();
      postMessage({ type: 'reset', schema: schema() });
      return;
    }
    const start = performance.now();
    const results = [];
    const before = totalChanges();
    for (const stmt of db.iterateStatements(data.sql)) {
      const columns = stmt.getColumnNames();
      const values = [];
      let rows = 0;
      while (stmt.step()) {
        rows++;
        if (values.length < 500) values.push(stmt.get());
      }
      if (columns.length) results.push({ columns, values, rows });
      completed++;
    }
    postMessage({
      type: 'result',
      results,
      ms: Math.round((performance.now() - start) * 10) / 10,
      schema: schema(),
      completed,
      modified: totalChanges() - before,
    });
  } catch (e) {
    // A previous statement may have changed the schema before this error.
    postMessage({ type: 'error', message: e.message, completed, schema: schema() });
  }
};
