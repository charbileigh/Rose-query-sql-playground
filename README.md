# Rose Query

A SQL practice playground with a fictional shop, four guided challenges and a browser-based SQLite database. The playground runs on GitHub Pages without a build step or a server database.

## Run the playground locally

From the folder containing `index.html`, start a static web server.

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open [Rose Query locally](http://127.0.0.1:8000/). The worker and SQLite WebAssembly files need HTTP. Opening `index.html` directly will not load the database.

## Choose a colour theme

Open **Theme** in the top right, or tap the landscape icon on a phone. Choose **Peach Sorbet** or **Mint Pop** for light mode, or **Classic Rose** (the default) or **Midnight Bloom** for dark mode.

Switching themes keeps your SQL, results and challenge in place. Your browser remembers the theme when local storage is available. With a keyboard, open the picker, press Tab to enter the choices, use the arrow keys to switch and press Escape to close.

## Practise

- Press **Run query** or **Ctrl/Cmd + Enter** to run SQL. Each result displays up to 500 rows and shows the full row count.
- Pick a challenge to see its task, reveal a hint or load the example answer. Prices are in South African rand.
- In **Find your favourites**, a R79 tea towel belongs to Home. Filtering by price alone returns four products. Filtering by category as well returns three.
- In **Connect the dots**, each of the 12 orders links to a customer through `orders.customer_id`. Matching the two primary keys accidentally returns eight rows and gives some orders the wrong customer.
- Edits stay in this tab. **Reset database** or a refresh restores the sample shop. After eight seconds, a long-running query stops and the database resets. The editor keeps your query for revision.
- SQL statements run in sequence. If a later statement fails, an earlier change can remain. Use an explicit transaction when practising rollbacks.

## Check an answer

Select a challenge and press **Check answer**. A separate worker runs one read-only query on a fresh copy of the shop, then compares its results with the example answer. Your existing tables and edits stay intact. **Run query** still works on your editable database.

The checker compares the number and order of columns, cell values and duplicate rows. It ignores column aliases and accepts different SQL that produces the expected result. Only challenges that ask for sorted output require the same row order. A match applies to this sample data. Other datasets can reveal differences.

## Run the optional hint API

Use Python 3.10 or later from the repository root. Start this server in place of the static server above.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m uvicorn tutor:app --host 127.0.0.1 --port 8000
```

Open [the playground](http://127.0.0.1:8000/) or [the interactive API docs](http://127.0.0.1:8000/docs). This first version selects written hints from `challenges.json`. It runs without model credentials. GitHub Pages uses the same hints locally, and the browser falls back to them if the API is unavailable.

### Try challenge 03

Select **Connect the dots**, paste this deliberately incorrect query and click **Check answer**.

```sql
SELECT o.id, c.name, o.status
FROM orders AS o
JOIN customers AS c ON o.id = c.id
ORDER BY o.id;
```

The checker finds eight rows where it expected twelve. Only the challenge ID and mismatch category go to the API. SQL and result rows stay in the browser.

```sh
curl -X POST http://127.0.0.1:8000/api/hint \
  -H 'Content-Type: application/json' \
  -d '{"challenge_id":"03","outcome":"too_few"}'
```

Change `o.id` in the join condition to `o.customer_id`, then check again. The corrected query matches all twelve orders.

## Browser and API tests

The tests start their own local server and use the bundled SQLite engine. Run these commands in a Python virtual environment.

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium
python3 -m unittest discover -s tests -v
```

Set `CHROMIUM_PATH` to use a local Chromium executable. The 12 examples in `tests/attempts.json` include both valid alternative answers and common mistakes.

## GitHub Pages

Serve the repository root and keep `vendor/` beside `index.html`. The app uses [sql.js](https://github.com/sql-js/sql.js) 1.13.0 under the [MIT licence](vendor/LICENSE). SQLite is in the public domain.
