# Crickllion

Crickllion is a daily six-ball cricket quiz. Everyone plays the same over from midnight UTC. Type a cricket answer on each ball, score up to 36 runs, and share a scorecard that keeps the answers hidden. The post-game review shows a six-run answer and its evidence for every ball.

The game runs on a static site with no dependencies, accounts, API keys, or paid hosting. The browser saves progress, streaks, and the selected light or dark theme on the current device.

## Run locally

Requires Python 3 and Node.js 22 or later.

```sh
npm run build
npm test
npm start
```

Open [http://localhost:8000](http://localhost:8000). The build reads the committed question banks and writes `site/puzzles.json`. The browser handles the midnight reset, so the site can serve new daily overs without deploying every day. Once the published calendar is exhausted, the game cycles through it.

## Content

- `content/puzzles.json` contains editorial questions and links to their sources.
- `content/generated.json` contains questions derived from published Cricsheet scorecards. Use `python3 scripts/build_cricsheet.py --help` for generation options.
- `scripts/build_schedule.py --strict` validates sources, answer evidence and scoring tiers, and requires at least 30 complete daily overs.

Each question has a stable ID, a category, a prompt, a source, and a list of accepted names with possible aliases, evidence, and a tier of 1, 2, 4, or 6. Tiers reflect editorial judgments or the generation script's familiarity proxy. A wrong guess can be retried during the 25-second clock. Skipping or running out of time scores a dot ball.

The match and register data used by Crickllion is derived from [Cricsheet](https://cricsheet.org/) and made available under the [Open Data Commons Attribution License](https://cricsheet.org/licensing/). Generated questions are limited to the matches supplied by Cricsheet in the stated window. Questions sourced elsewhere link to the underlying source.

## Deploy

Use GitHub Pages with **GitHub Actions** as the publishing source in repository settings. The Pages workflow tests the game and builds and publishes `site/` on pushes to `main`. The answer bank and scoring are delivered to the browser, so scores are meant for friendly sharing.
