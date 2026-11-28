import test from "node:test";
import assert from "node:assert/strict";
import { dailyForDate, matchAnswer, msUntilReset, normalizeAnswer, shareText, todayUTC } from "../site/game.js";

const question = { answers: [
  { name: "Virat Kohli", aliases: ["King Kohli"], runs: 6 },
  { name: "Rohit Sharma", runs: 4 },
  { name: "Chris Gayle", runs: 6 },
] };

test("normalizes accents and punctuation", () => {
  assert.equal(normalizeAnswer("  José O’Neill! "), "jose o neill");
});

test("matches explicit aliases and unique surnames", () => {
  assert.deepEqual(matchAnswer(question, "king kohli"), { status: "match", answer: question.answers[0] });
  assert.deepEqual(matchAnswer(question, "Sharma"), { status: "match", answer: question.answers[1] });
});

test("reports duplicated surnames and rejects short fuzzy guesses", () => {
  const q = { answers: [{ name: "Sam Curran" }, { name: "Tom Curran" }] };
  assert.deepEqual(matchAnswer(q, "curran"), { status: "ambiguous" });
  assert.deepEqual(matchAnswer(question, "Virat Kolh"), { status: "miss" });
});

test("accepts one-character errors in a unique full-name guess", () => {
  assert.deepEqual(matchAnswer(question, "Virat Kohlii"), { status: "match", answer: question.answers[0] });
});

test("selects scheduled days and cycles after the published schedule", () => {
  const data = { startDate: "2026-11-28", days: [["a"], ["b"]] };
  assert.equal(dailyForDate(data, "2026-11-27").status, "before-launch");
  assert.deepEqual(dailyForDate(data, "2026-11-29").questions, ["b"]);
  assert.deepEqual(dailyForDate(data, "2026-11-30"), {
    dayNumber: 3, cycleDay: 1, cycle: 2, dateKey: "2026-11-30", questions: ["a"], status: "cycle",
  });
  assert.throws(() => dailyForDate({ ...data, startDate: "2026-02-30" }, "2026-11-28"), /Dates must use/);
  assert.throws(() => dailyForDate(data, "2026-02-30"), /Dates must use/);
});

test("uses UTC for date and reset calculations", () => {
  const now = new Date("2026-11-28T23:30:00.000Z");
  assert.equal(todayUTC(now), "2026-11-28");
  assert.equal(msUntilReset(now), 30 * 60 * 1000);
});

test("creates compact share text without revealing names", () => {
  assert.equal(shareText({ dayNumber: 1, results: [{ runs: 4 }, { runs: 6 }, { runs: 0 }, { runs: 6 }, { runs: 4 }, { runs: 6 }] }), "Crickllion #1 · 26/36\n4 6 0 6 4 6");
});
