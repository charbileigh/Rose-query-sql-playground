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

## Find Rose Tutor

Look above the SQL editor for **Rose Tutor**. Pick any challenge and choose **Show hint** before checking your answer.

Select **Try a JOIN** to run and check a query that returns eight of the twelve orders. Open **Get another clue** for a written hint. If you've already typed your own SQL, **Choose a challenge** keeps your draft in place.

On GitHub Pages, the tutor displays **Written hints**. You can use all four challenges without setting up an account or API key.

## Check an answer

Select a challenge and press **Check answer**. A separate worker runs one read-only query on a fresh copy of the shop, then compares its results with the example answer. Your existing tables and edits stay intact. **Run query** still works on your editable database.

The checker compares the number and order of columns, cell values and duplicate rows. It ignores column aliases and accepts different SQL that produces the expected result. Only challenges that ask for sorted output require the same row order. A match applies to this sample data. Other datasets can reveal differences.

When a query runs but its result differs, the checker gives a first hint. Open **Get another clue** for a second way to think about the problem. All four challenges include written clues for GitHub Pages and local use. Editing the SQL, switching challenges or checking again clears the previous clue.

## Run the optional hint API

Use Python 3.10 or later from the repository root. Start this server in place of the static server above.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m uvicorn tutor:app --host 127.0.0.1 --port 8000
```

Open [the playground](http://127.0.0.1:8000/) or [the interactive API docs](http://127.0.0.1:8000/docs). Without a key, FastAPI uses the same written hints as GitHub Pages.

### Enable OpenAI locally

Stop the local server with Ctrl+C. In the same virtual environment, run the following in a macOS or Linux terminal. The prompt hides the key and keeps it out of your command history.

```sh
OPENAI_API_KEY="$(python3 -c 'from getpass import getpass; print(getpass("OpenAI API key (hidden) "))')" \
  python3 -m uvicorn tutor:app --host 127.0.0.1 --port 8000
```

Refresh the playground and look for **OpenAI configured** in Rose Tutor. **Ask AI for another clue** appears after a result mismatch. Only opening that clue requests generation, which can use your provider quota. A successful reply changes the status to **OpenAI active**. If generation fails, the tutor shows **AI unavailable** and gives a written clue. Closing and reopening the clue reuses the same response until the next check or edit. Correct answers and SQL errors stay local.

FastAPI sends OpenAI the challenge task, sample table definitions, mismatch category and first written hint. The learner's SQL, result rows and reference query stay out of the model request. The model can suggest a next step, but it cannot see the exact mistake or change the grade. The browser labels generated text **AI clue · OpenAI**. A timeout, failed request or rejected reply displays a written practice clue instead.

The default model is `gpt-5.4-mini`. Set `ROSE_QUERY_MODEL` to override it. See [OpenAI API keys](https://developers.openai.com/api/docs/quickstart) and [structured output](https://developers.openai.com/api/docs/guides/structured-outputs). Keep credentials in the server environment, outside browser code and repository files. This local API has no user authentication or request quotas. Add those controls before making a paid endpoint public.

### Try challenge 03

Choose **Try a JOIN** in Rose Tutor, or select **Connect the dots**, paste this deliberately incorrect query and click **Check answer**.

```sql
SELECT o.id, c.name, o.status
FROM orders AS o
JOIN customers AS c ON o.id = c.id
ORDER BY o.id;
```

The checker finds eight rows where it expected twelve. Ask for another clue. The written clue asks you to compare orders 1 and 4. For a generated clue, check that it helps you distinguish the order number from the buyer's identifier without giving a complete query.

To try the same follow-up directly against FastAPI, run this in another terminal. Omitting `mode` returns the first written hint. With `mode` set to `clue`, check the response's `source` field for `openai` or `rules`.

```sh
curl -X POST http://127.0.0.1:8000/api/hint \
  -H 'Content-Type: application/json' \
  -d '{"challenge_id":"03","outcome":"too_few","mode":"clue"}'
```

Change `o.id` in the join condition to `o.customer_id`, then check again. The corrected query matches all twelve orders.

## Browser and API tests

The tests start their own local server and use the bundled SQLite engine. Run these commands in a Python virtual environment.

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium
python3 -m unittest discover -s tests -v
```

Set `CHROMIUM_PATH` to use a local Chromium executable. The 12 examples in `tests/attempts.json` include both valid alternative answers and common mistakes. Tests simulate OpenAI responses and never need a real key. They verify how the app handles a response. Review real clues separately for teaching quality.

For model comparisons, the `hint_model` logger emits the challenge ID, mismatch category, prompt version, model, outcome and latency at INFO level. Record whether each generated clue meets the challenge criterion. Count written fallbacks separately from successful generations.

## GitHub Pages

Serve the repository root and keep `vendor/` beside `index.html`. The app uses [sql.js](https://github.com/sql-js/sql.js) 1.13.0 under the [MIT licence](vendor/LICENSE). SQLite is in the public domain.

If the hints fail to load, use **Retry hints** above the editor. This reloads the challenges while keeping your query and any changes to the sample shop.

When publishing a change to the playground, give `app.js` and `style.css` in `index.html` the same new `?v=` value. The script passes that version to the challenge catalogue, workers and seed data. This keeps a returning visitor's browser from reusing older files with a newer page.
