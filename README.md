# Crickllion

A daily cricket quiz played as one over: six balls, six questions, 25 seconds each. The less obvious your answer, the more runs it scores. Everyone gets the same over each day.

[![Crickllion demo](docs/media/crickllion-demo.gif)](docs/media/crickllion-demo.mp4)

**Play it:** [keshavperi.github.io/crickllion](https://keshavperi.github.io/crickllion/) · [Watch the demo](docs/media/crickllion-demo.mp4)

## What it does

- Six questions a day, from World Cup winners to IPL run scorers, with a 25-second clock per ball.
- Answers score 1, 2, 4 or 6 runs depending on how deep a cut they are, up to 36 for the over.
- A wrong guess can be retried while the clock runs. Running out of time is a dot ball.
- After the over, every answer is revealed with its evidence and a link to its source.
- Share a scorecard that hides the answers, keep a streak, and switch between light and dark themes.

## How it works

The game is a static website with no accounts, no API keys and no paid hosting. Questions come from two places: a hand-written set with sources, and a larger set generated from public [Cricsheet](https://cricsheet.org/) match data. A build script checks every question's sources, accepted answers and scoring tier, then lays out at least 30 days of overs. The browser picks the day's over and saves progress on the device.

## How I built it

I designed the game, the scoring idea and the question rules, and built it with AI coding agents. The agents wrote the code and the Cricsheet question generator to that brief; the validation script and tests keep the generated questions honest.

## Tech

HTML, CSS, JavaScript, Python (question generation and validation), Node.js tests, GitHub Actions, GitHub Pages.

---

## For developers

### Run locally

Requires Python 3 and Node.js 22 or later.

```sh
npm run build
npm test
npm start
```

Open [http://localhost:8000](http://localhost:8000). The build reads the committed question banks and writes `site/puzzles.json`. The browser handles the midnight reset, so the site can serve new daily overs without deploying every day. Once the published calendar is exhausted, the game cycles through it.

### Content

- `content/puzzles.json` contains editorial questions and links to their sources.
- `content/generated.json` contains questions derived from published Cricsheet scorecards. Use `python3 scripts/build_cricsheet.py --help` for generation options.
- `scripts/build_schedule.py --strict` validates sources, answer evidence and scoring tiers, and requires at least 30 complete daily overs.

Each question has a stable ID, a category, a prompt, a source, and a list of accepted names with possible aliases, evidence, and a tier of 1, 2, 4, or 6. Tiers reflect editorial judgments or the generation script's familiarity proxy. A wrong guess can be retried during the 25-second clock. Skipping or running out of time scores a dot ball.

The match and register data used by Crickllion is derived from [Cricsheet](https://cricsheet.org/) and made available under the [Open Data Commons Attribution License](https://cricsheet.org/licensing/). Generated questions are limited to the matches supplied by Cricsheet in the stated window. Questions sourced elsewhere link to the underlying source.

### Deploy

Use GitHub Pages with **GitHub Actions** as the publishing source in repository settings. The Pages workflow tests the game and builds and publishes `site/` on pushes to `main`. The answer bank and scoring are delivered to the browser, so scores are meant for friendly sharing.
