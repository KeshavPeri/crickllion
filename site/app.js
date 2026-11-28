import { dailyForDate, matchAnswer, msUntilReset, shareText, todayUTC } from "./game.js";

const ballSeconds = 25;
const statePrefix = "crickllion.over.";
const calls = { 0: "Dot ball.", 1: "A single.", 2: "Two runs.", 4: "Four to the rope!", 6: "That’s a six!" };
const game = document.querySelector("#game");
const balls = document.querySelector("#balls");
const score = document.querySelector("#total-score");
const rules = document.querySelector("#rules");
const nextOver = document.querySelector("#next-over");
const themeButton = document.querySelector("#theme-button");
const systemTheme = matchMedia("(prefers-color-scheme: dark)");
const dateFormatter = new Intl.DateTimeFormat("en", { month: "long", day: "numeric", timeZone: "UTC" });

let schedule;
let daily;
let state;
let phase;
let clock;

function getSaved(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function setSaved(key, value) {
  try { localStorage.setItem(key, value); } catch { /* The game can run without browser storage. */ }
}

function loadState() {
  const pending = { results: [], deadline: null };
  try {
    const saved = JSON.parse(getSaved(statePrefix + daily.dateKey));
    if (!Array.isArray(saved?.results) || saved.results.length > daily.questions.length) return pending;
    const results = saved.results.map((result, index) => {
      const question = daily.questions[index];
      if (question.id !== result.id) throw new Error("Puzzle changed");
      if (!result.name) return { id: question.id, runs: 0 };
      const correct = question.answers.find(answer => answer.name === result.name);
      if (!correct) throw new Error("Answer bank changed");
      return { id: question.id, name: correct.name, runs: correct.runs };
    });
    return { results, deadline: Number.isFinite(saved.deadline) ? saved.deadline : null };
  } catch {
    return pending;
  }
}

function saveState() {
  setSaved(statePrefix + daily.dateKey, JSON.stringify(state));
}

function selectTemplate(id) {
  game.replaceChildren(document.getElementById(id + "-template").content.cloneNode(true));
  return selector => game.querySelector(selector);
}

function totalRuns() {
  return state.results.reduce((total, result) => total + result.runs, 0);
}

function refreshScoreboard(celebrate = false) {
  score.textContent = totalRuns();
  balls.replaceChildren();
  daily.questions.forEach((question, index) => {
    const result = state.results[index];
    const ball = document.createElement("li");
    ball.textContent = result ? result.runs : "–";
    ball.setAttribute("aria-label", `Ball ${index + 1}, ${result ? result.runs + " runs" : "unplayed"}`);
    if (result) ball.classList.add("scored");
    if (result?.runs >= 4) ball.dataset.boundary = result.runs;
    if (celebrate && result?.runs && index === state.results.length - 1) {
      ball.dataset.celebrate = result.runs;
    }
    if (phase === "ball" && index === state.results.length) ball.setAttribute("aria-current", "step");
    balls.append(ball);
  });
}

function drawTheme() {
  const dark = document.documentElement.dataset.theme === "dark"
    || (!document.documentElement.dataset.theme && systemTheme.matches);
  themeButton.textContent = dark ? "☼" : "☾";
  themeButton.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  document.querySelector('meta[name="theme-color"]').content = dark ? "#071b25" : "#e9f5ed";
}

function updateResetClock() {
  const seconds = Math.ceil(msUntilReset() / 1000);
  nextOver.textContent = [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map(unit => String(unit).padStart(2, "0")).join(":");
  if (daily && daily.dateKey !== todayUTC() && (phase === "intro" || phase === "waiting")) openDay();
}

function renderIntro() {
  phase = "intro";
  const find = selectTemplate("intro");
  find("[data-over-label]").textContent = `Daily over #${daily.dayNumber}`;
  refreshScoreboard();
}

function startBall() {
  state.deadline = Date.now() + ballSeconds * 1000;
  saveState();
  renderBall(true);
}

function renderBall(focusInput = false) {
  phase = "ball";
  const index = state.results.length;
  const question = daily.questions[index];
  const find = selectTemplate("ball");
  const input = find("#guess");
  find("[data-ball-label]").textContent = `Ball ${index + 1} of ${daily.questions.length}`;
  find("[data-category]").textContent = question.category;
  find("[data-question]").textContent = question.prompt;
  find("form").addEventListener("submit", event => {
    event.preventDefault();
    if (Date.now() >= state.deadline) return finishBall();
    const guess = input.value.trim();
    if (!guess) return;
    const result = matchAnswer(question, guess);
    if (result.status === "match") return finishBall(result.answer);
    find("[data-hint]").textContent = result.status === "ambiguous"
      ? "That could be more than one answer. Try the full name."
      : "That answer didn’t match. Try another.";
    input.select();
  });
  refreshScoreboard();
  if (focusInput) input.focus({ preventScroll: true });
  const tick = () => {
    const seconds = Math.min(ballSeconds, Math.ceil((state.deadline - Date.now()) / 1000));
    if (seconds <= 0) return finishBall();
    find("[data-seconds]").textContent = seconds;
    find("progress").value = seconds;
    find("[data-time]").classList.toggle("urgent", seconds <= 5);
  };
  clearInterval(clock);
  clock = setInterval(tick, 150);
  tick();
}

function finishBall(answer) {
  if (phase !== "ball") return;
  clearInterval(clock);
  const question = daily.questions[state.results.length];
  state.results.push({ id: question.id, name: answer?.name, runs: answer?.runs ?? 0 });
  state.deadline = null;
  saveState();
  renderBetween(true);
}

function renderBetween(scoredNow = false) {
  phase = "between";
  const find = selectTemplate("between");
  const result = state.results.at(-1);
  const shot = find(".shot");
  if (shot && result.runs) {
    shot.hidden = false;
    shot.dataset.runs = result.runs;
    shot.classList.toggle("shot-animate", scoredNow);
    find("[data-runs-gained]").textContent = `+${result.runs}`;
  }
  find("[data-ball-label]").textContent = `Ball ${state.results.length} of ${daily.questions.length}`;
  find("[data-call]").textContent = calls[result.runs];
  find("[data-outcome]").textContent = result.name || "You can review the answers at the end of the over.";
  find("[data-next-label]").textContent = state.results.length === daily.questions.length ? "See your scorecard" : "Next ball";
  refreshScoreboard(scoredNow);
  if (scoredNow) find("[data-action=next]").focus({ preventScroll: true });
}

function getStreak() {
  const day = new Date(daily.dateKey + "T00:00:00Z");
  let count = 1;
  for (;;) {
    day.setUTCDate(day.getUTCDate() - 1);
    try {
      const saved = JSON.parse(getSaved(statePrefix + todayUTC(day)));
      if (saved?.results?.length !== 6) return count;
    } catch {
      return count;
    }
    count++;
  }
}

function reviewBall(question, index, result) {
  const reveal = question.answers.find(answer => answer.runs === 6);
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const badge = document.createElement("strong");
  badge.textContent = `${result.runs} ${result.runs === 1 ? "run" : "runs"}`;
  summary.append(badge, " · " + question.prompt);
  const played = document.createElement("p");
  played.textContent = result.name ? `You played ${result.name}.` : "Dot ball.";
  const evidence = document.createElement("p");
  const name = document.createElement("strong");
  name.textContent = reveal.name;
  evidence.append("Six-run answer · ", name, reveal.evidence ? ` — ${reveal.evidence}` : "");
  const source = document.createElement("p");
  const link = document.createElement("a");
  link.href = reveal.url || question.source.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = question.source.label;
  link.setAttribute("aria-label", `Source for ball ${index + 1}, ${question.source.label}`);
  source.append(link);
  details.append(summary, played, evidence, source);
  return details;
}

function renderResults(focusTitle = false) {
  phase = "results";
  const find = selectTemplate("result");
  find("[data-over-label]").textContent = `Daily over #${daily.dayNumber}`;
  find("[data-total]").textContent = totalRuns();
  const streak = getStreak();
  find("[data-streak]").textContent = `${streak}-day streak`;
  const review = find("[data-review]");
  daily.questions.forEach((question, index) => review.append(reviewBall(question, index, state.results[index])));
  refreshScoreboard();
  if (focusTitle) {
    const title = find("h1");
    title.tabIndex = -1;
    title.focus({ preventScroll: true });
  }
}

async function shareScorecard() {
  const url = new URL("./", location.href).href;
  const text = `${shareText({ dayNumber: daily.dayNumber, results: state.results })}\n${url}`;
  if (typeof navigator.share === "function") {
    try {
      await navigator.share({ text });
      return;
    } catch (error) {
      if (error.name === "AbortError") return;
    }
  }
  const status = game.querySelector("[data-share-status]");
  try {
    await navigator.clipboard.writeText(text);
    status.textContent = "Scorecard copied.";
  } catch {
    const fallback = game.querySelector(".share-fallback");
    fallback.hidden = false;
    fallback.value = text;
    fallback.focus();
    fallback.select();
    status.textContent = "Copy the selected scorecard.";
  }
}

function openDay() {
  clearInterval(clock);
  daily = dailyForDate(schedule, todayUTC());
  document.querySelector("#score-date").textContent = dateFormatter.format(new Date(daily.dateKey + "T00:00:00Z"));
  game.setAttribute("aria-busy", "false");
  state = loadState();
  if (daily.status === "before-launch") {
    phase = "waiting";
    const message = document.createElement("p");
    message.className = "lede";
    message.textContent = `The first over opens ${dateFormatter.format(new Date(schedule.startDate + "T00:00:00Z"))}.`;
    game.replaceChildren(message);
    return;
  }
  if (state.results.length === daily.questions.length) renderResults();
  else if (state.deadline) renderBall();
  else if (state.results.length) renderBetween();
  else renderIntro();
}

game.addEventListener("click", event => {
  const action = event.target.closest("[data-action]")?.dataset.action;
  if (action === "start") startBall();
  if (action === "skip") finishBall();
  if (action === "next") {
    if (state.results.length === daily.questions.length) renderResults(true);
    else startBall();
  }
  if (action === "share") void shareScorecard();
});
document.querySelector("#rules-button").addEventListener("click", () => rules.showModal());
themeButton.addEventListener("click", () => {
  const nextTheme = themeButton.getAttribute("aria-label").includes("light") ? "light" : "dark";
  document.documentElement.dataset.theme = nextTheme;
  setSaved("crickllion.theme", nextTheme);
  drawTheme();
});
systemTheme.addEventListener("change", drawTheme);
drawTheme();
updateResetClock();
setInterval(updateResetClock, 1000);
addEventListener("storage", event => {
  if (daily && event.key === statePrefix + daily.dateKey) openDay();
});

try {
  const response = await fetch(new URL("./puzzles.json", import.meta.url), { cache: "no-cache" });
  if (!response.ok) throw new Error("Puzzle schedule is unavailable");
  schedule = await response.json();
  openDay();
} catch {
  game.setAttribute("aria-busy", "false");
  const error = document.createElement("p");
  error.className = "lede";
  error.textContent = "Today’s over couldn’t load. Refresh to try again.";
  game.replaceChildren(error);
}
