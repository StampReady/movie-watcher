# Movie Watcher

Get notified when a movie you're waiting on becomes available to stream, rent, or buy.

Runs free on GitHub Actions — no server, no computer left on, nothing to install.

---

## Setup (about 5 minutes)

### 1. Fork this repository

Click **Fork** at the top right. Everything below happens in *your* copy.

### 2. Get a TMDB API key (free)

1. Create an account at [themoviedb.org](https://www.themoviedb.org/signup)
2. Go to [Settings → API](https://www.themoviedb.org/settings/api)
3. Request an API key — choose **Developer**, it's approved instantly
4. Copy the key labelled **API Key (v3 auth)**

### 3. Choose how you want to be notified

**Option A — Webhook (recommended, no password needed)**

Paste one URL and you're done. Any of these work:

| Service | How to get a URL |
|---|---|
| **Discord** | Server Settings → Integrations → Webhooks → New Webhook → Copy URL |
| **Slack** | [Create an incoming webhook](https://api.slack.com/messaging/webhooks) |
| **ntfy.sh** | Pick any topic name → your URL is `https://ntfy.sh/your-topic-name`. Install the app, subscribe to that topic. No signup at all. |

**Option B — Email**

Works, but Gmail requires **2-Step Verification enabled** plus a
[16-character App Password](https://myaccount.google.com/apppasswords).
Your normal Gmail password will *not* work. This is the step most people get
stuck on — if you don't need email specifically, use a webhook.

### 4. Add your secrets

In your fork: **Settings → Secrets and variables → Actions → New repository secret**

Always add:

| Secret | Value |
|---|---|
| `TMDB_API_KEY` | Your TMDB v3 API key |

Then **either** the webhook secret:

| Secret | Value |
|---|---|
| `WEBHOOK_URL` | The webhook URL from step 3 |

**or** the email secrets:

| Secret | Value |
|---|---|
| `NOTIFY_EMAIL` | Where to send alerts |
| `SMTP_HOST` | e.g. `smtp.gmail.com` |
| `SMTP_PORT` | `587` |
| `SMTP_USER` | Your sending address |
| `SMTP_PASS` | Your app password |

> Secrets are stored encrypted by GitHub and are never visible in the repository,
> even though your fork is public. This is why your email address goes in a
> secret rather than in `config.json`.

### 5. Edit your watchlist

Edit `config.json` directly on GitHub (click the file → pencil icon):

```json
{
  "region": "US",
  "confirm_runs": 2,
  "categories": ["flatrate", "free", "ads", "rent", "buy"],
  "movies": [
    { "title": "Dune: Part Two", "year": 2024 },
    { "title": "Oppenheimer" }
  ]
}
```

### 6. Turn it on

Go to the **Actions** tab and click **I understand my workflows, enable them**.
Then open **Check movie availability** → **Run workflow** to test it immediately.

It now runs once a day on its own.

---

## Configuration reference

| Key | Default | Meaning |
|---|---|---|
| `region` | `"US"` | Two-letter country code. Availability is per-country. |
| `confirm_runs` | `2` | How many consecutive runs a provider must appear in before you're alerted. See *Why the delay* below. |
| `categories` | all five | Which kinds of availability to watch. Options: `flatrate` (subscription streaming), `free`, `ads` (free with ads), `rent`, `buy`. |
| `movies[].title` | — | The movie title. |
| `movies[].year` | — | Optional. Use it when a title is ambiguous — `"Dune"` matches both 1984 and 2021. |

### Why the delay before alerting?

TMDB's availability data churns: a provider can appear, vanish, and reappear
within a day. Alerting on first sighting produces false alarms, so a provider
must show up on `confirm_runs` *consecutive* runs before you hear about it.

With the default daily schedule and `confirm_runs: 2`, you'll hear about a new
release within about two days, and you won't get woken up by data noise. Set it
to `1` for immediate alerts if you'd rather have speed than quiet.

### Changing the schedule

Edit the `cron` line in `.github/workflows/check.yml`.
`"0 13 * * *"` is daily at 13:00 UTC. [crontab.guru](https://crontab.guru) helps.

Note: GitHub runs scheduled jobs on shared infrastructure, so the actual time
drifts by several minutes to occasionally an hour. Don't rely on it being exact.

---

## Running locally instead

Requires Python 3.9+. No dependencies to install.

```bash
git clone https://github.com/YOUR-USERNAME/movie-watcher
cd movie-watcher
```

Create a `.env` file with the same variable names listed in step 4
(`TMDB_API_KEY=...`, `WEBHOOK_URL=...`, and so on), then:

```bash
python -m watcher --dry-run   # prints what it would send, changes nothing
python -m watcher             # real run
```

`--dry-run` is the right way to check your setup before turning the schedule on.

To run it on a schedule locally, point Windows Task Scheduler or cron at
`python -m watcher`.

---

## How it works

1. Resolves each title to a TMDB id once, then caches it in `state.json`
2. Fetches `/movie/{id}/watch/providers` for your region
3. Compares against the providers recorded in `state.json`
4. Sends **one summary message per run**, never one per movie
5. Commits the updated `state.json` back to your fork

If a title can't be found, you get a one-line warning in the message rather than
a failed run. If TMDB is unreachable for a movie, its previous state is kept so
you don't get re-alerted for everything on the next run.

The run exits non-zero — visibly failing in the Actions tab — if the API key is
missing or rejected, if `config.json` is malformed, or if no delivery channel is
configured. It will not silently do nothing.

---

## Limitations

- **No price data.** TMDB's provider endpoint reports *that* a movie is rentable,
  not what it costs. Price-drop tracking needs a paid API
  ([Watchmode](https://api.watchmode.com/) is the usual choice).
- **Availability only, one region per config.**
- **Movies only.** TV shows use a different TMDB endpoint and aren't supported.

---

## Testing

```bash
python -m pytest
```

---

## Attribution

Watch-provider data is supplied by [JustWatch](https://www.justwatch.com/) via
[TMDB](https://www.themoviedb.org/). TMDB's terms require this attribution
wherever the data is displayed — it is included in every message the watcher
sends. Please leave it in place.

This product uses the TMDB API but is not endorsed or certified by TMDB.
