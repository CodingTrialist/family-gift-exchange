# Family Gift Exchange

A Python-powered web app (and terminal CLI) for organizing a family gift exchange for up to **20 family members**.

## Rules Enforced

1. **No self-gifting** — nobody draws their own name.
2. **No spouses** — spouses cannot give to each other (both ways).
3. **No parents & children** — parents cannot give to their children, and children cannot give to their parents (both ways).
4. **No repeating last year** — nobody gives to the same person they gave to last year.
5. **Easy Reruns without History** — click **Rerun Analysis** anytime for a fresh valid draw, or click **Had them last year** on any pair to record that match and immediately rerun.

## Project Structure

- `matcher.py` — Pure Python matching engine using randomized backtracking with the Minimum Remaining Values (MRV) heuristic.
- `app.py` — Zero-dependency Python WSGI web server serving the UI and `/api/draw` endpoint.
- `cli.py` — Interactive command-line interface for running the exchange in your terminal.
- `static/` — Graphical web interface (`index.html`, `styles.css`, `app.js`).
- `tests/test_matcher.py` — Unit tests for all matching rules and edge cases.

## Running Locally (Zero Setup)

No `pip install` needed — it uses only the Python 3 standard library:

```bash
# Start the web app
python3 app.py
```

Then open **http://127.0.0.1:8000** in your browser.

### Run the Terminal CLI

```bash
# Try it with the built-in 8-person sample family
python3 cli.py --sample

# Or enter your own family interactively
python3 cli.py
```

### Run Unit Tests

```bash
python3 -m unittest discover -s tests -v
```

## Publishing to the Web (Railway)

This project is pre-configured for **Railway** (`requirements.txt`, `Procfile`, and `railway.json`).

1. Push this folder to a new GitHub repository.
2. Sign in at [railway.com](https://railway.com) with GitHub.
3. Click **New Project → Deploy from GitHub Repo** and select your repository.
4. Railway will automatically install `gunicorn`, start the app, and verify `/api/health`.
5. In your Railway service, open **Settings → Networking → Generate Domain** to get your shareable public URL!
