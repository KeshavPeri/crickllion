/** Pure game rules for Crickllion. No browser or storage dependencies. */

const DAY_MS = 24 * 60 * 60 * 1000;

export function normalizeAnswer(value) {
  return String(value ?? "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLocaleLowerCase("en")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim()
    .replace(/\s+/g, " ");
}

function namesFor(answer) {
  const names = [answer.name, ...(Array.isArray(answer.aliases) ? answer.aliases : [])]
    .map(normalizeAnswer)
    .filter(Boolean);
  return [...new Set(names)];
}

function editDistanceAtMostOne(a, b) {
  if (Math.abs(a.length - b.length) > 1) return false;
  let i = 0, j = 0, edits = 0;
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) { i++; j++; continue; }
    if (++edits > 1) return false;
    if (a.length > b.length) i++;
    else if (b.length > a.length) j++;
    else { i++; j++; }
  }
  if (i < a.length || j < b.length) edits++;
  return edits <= 1;
}

/** Exact full-name/alias, unique surname, or one-character typo for long full names. */
export function matchAnswer(question, guess) {
  const input = normalizeAnswer(guess);
  if (!input) return { status: "miss" };
  const answers = question?.answers ?? [];
  const entries = answers.map(answer => ({ answer, names: namesFor(answer) }));

  const exact = entries.filter(({ names }) => names.includes(input));
  if (exact.length === 1) return { status: "match", answer: exact[0].answer };
  if (exact.length > 1) return { status: "ambiguous" };

  if (!input.includes(" ")) {
    const surnames = entries.filter(({ answer }) => {
      const surname = normalizeAnswer(answer.name).split(" ").at(-1);
      return surname === input;
    });
    if (surnames.length === 1) return { status: "match", answer: surnames[0].answer };
    if (surnames.length > 1) return { status: "ambiguous" };
  }

  // Avoid accepting short/fuzzy fragments; apply typo tolerance only to full names.
  if (input.length >= 6 && input.includes(" ")) {
    const near = entries.filter(({ names }) => names.some(name => name.length >= 6 && name.includes(" ") && editDistanceAtMostOne(input, name)));
    if (near.length === 1) return { status: "match", answer: near[0].answer };
    if (near.length > 1) return { status: "ambiguous" };
  }
  return { status: "miss" };
}

function utcDayNumber(date) {
  return Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()) / DAY_MS;
}

export function todayUTC(now = new Date()) {
  const date = now instanceof Date ? now : new Date(now);
  return date.toISOString().slice(0, 10);
}

/** Return the daily six-question set, cycling the published schedule indefinitely. */
export function dailyForDate(data, dateKey) {
  const days = data?.days;
  if (!Array.isArray(days) || days.length === 0) throw new Error("Schedule must contain at least one day");
  const start = new Date(`${data.startDate}T00:00:00.000Z`);
  const requested = new Date(`${dateKey}T00:00:00.000Z`);
  const validDay = (key, date) => /^\d{4}-\d{2}-\d{2}$/.test(key ?? "")
    && !Number.isNaN(date.getTime())
    && date.toISOString().slice(0, 10) === key;
  if (!validDay(data.startDate, start) || !validDay(dateKey, requested)) {
    throw new Error("Dates must use YYYY-MM-DD");
  }
  const elapsed = utcDayNumber(requested) - utcDayNumber(start);
  if (elapsed < 0) return { dayNumber: 0, dateKey, questions: [], status: "before-launch" };
  const cycleIndex = elapsed % days.length;
  return {
    dayNumber: elapsed + 1,
    cycleDay: cycleIndex + 1,
    cycle: Math.floor(elapsed / days.length) + 1,
    dateKey,
    questions: days[cycleIndex],
    status: elapsed < days.length ? "scheduled" : "cycle",
  };
}

export function msUntilReset(now = new Date()) {
  const date = now instanceof Date ? now : new Date(now);
  const next = Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + 1);
  return Math.max(0, next - date.getTime());
}

/** Format six per-ball run values as a spoiler-free score card. */
export function shareText({ dayNumber, results = [], total = 36 }) {
  const runs = results.slice(0, 6).map(result => {
    const value = Number(result?.runs ?? result?.answer?.runs ?? 0);
    return Number.isFinite(value) ? Math.max(0, Math.min(6, value)) : 0;
  });
  const score = runs.reduce((sum, value) => sum + value, 0);
  return `Crickllion #${dayNumber} · ${score}/${total}\n${runs.join(" ")}`;
}
