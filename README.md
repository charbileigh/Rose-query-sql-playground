# Rose Query
A dark pink, browser-only SQL practice playground built with HTML, CSS, JavaScript and SQLite (sql.js 1.13.0 / WebAssembly).

## Run locally
Serve the dist folder with any static HTTP server, for example `python -m http.server 8000 --directory dist`, then open http://localhost:8000. Opening index.html directly as a file is not supported because the application uses a Web Worker and WebAssembly.

## GitHub Pages
Copy everything inside dist to the root of your GitHub repository. In Settings → Pages choose Deploy from a branch, select your branch and /(root). Keep the vendor folder alongside index.html. No build, API key or server database is required.

## Features
- Real SQLite queries, including SELECT, JOIN, aggregates and data/schema changes.
- Fictional shop database: customers, products, orders and order_items. Prices in ZAR.
- Four guided challenges with hints and example answers (not automatic grading).
- Live schema explorer and multiple query result sets; at most 500 displayed rows per result.
- Query execution in a worker, with an 8-second timeout that resets the database.
- All database edits are tab-local and disappear on refresh or reset. Multi-statement queries are not automatically transactional: earlier statements may remain applied after a later error. Use explicit transactions to practise transaction control.
- Responsive dark pink layout and Ctrl/Cmd + Enter shortcut.

Third-party dependency: sql.js, MIT licensed. See dist/vendor/LICENSE. SQLite is in the public domain.
