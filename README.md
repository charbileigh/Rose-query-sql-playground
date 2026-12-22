# Rose Query

A SQL practice playground with a fictional shop, four guided challenges and a browser-based SQLite database. The playground runs on GitHub Pages without a build step or a server database.

## Run locally

From the folder containing `index.html`, start a static web server.

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open [Rose Query locally](http://127.0.0.1:8000/). The worker and SQLite WebAssembly files need HTTP. Opening `index.html` directly will not load the database.

## Practise

- Press **Run query** or **Ctrl/Cmd + Enter** to run SQL. Each result displays up to 500 rows and shows the full row count.
- Pick a challenge to see its task, reveal a hint or load the example answer. Prices are in South African rand.
- In **Find your favourites**, a R79 tea towel belongs to Home. Filtering by price alone returns four products. Filtering by category as well returns three.
- In **Connect the dots**, each of the 12 orders links to a customer through `orders.customer_id`. Matching the two primary keys accidentally returns eight rows and gives some orders the wrong customer.
- Edits stay in this tab. **Reset database** or a refresh restores the sample shop. After eight seconds, a long-running query stops and the database resets. The editor keeps your query for revision.
- SQL statements run in sequence. If a later statement fails, an earlier change can remain. Use an explicit transaction when practising rollbacks.

## Browser tests

The tests start their own local server and use the bundled SQLite engine. Run these commands in a Python virtual environment.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 -m unittest discover -s tests -v
```

Set `CHROMIUM_PATH` to use a local Chromium executable.

## GitHub Pages

Serve the repository root and keep `vendor/` beside `index.html`. The app uses [sql.js](https://github.com/sql-js/sql.js) 1.13.0 under the [MIT licence](vendor/LICENSE). SQLite is in the public domain.
