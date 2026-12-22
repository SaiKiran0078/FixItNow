import assert from "node:assert/strict";
import test from "node:test";
import { addDays, formatDate, friendlyHour, initials, money, pluralize, timeAgo, timeRange, todayIn, toMinor } from "../src/lib/format.js";

test("money formats integer paise as rupees", () => {
  assert.equal(money(49900).replace(/\s/g, ""), "₹499");
  assert.equal(money(117764).replace(/\s/g, ""), "₹1,177.64");
  assert.equal(money(0).replace(/\s/g, ""), "₹0");
  assert.equal(money(12345678).replace(/\s/g, ""), "₹1,23,456.78"); // Indian digit grouping
  assert.equal(money(undefined).replace(/\s/g, ""), "₹0");
});

test("toMinor parses typed rupees exactly, no float drift", () => {
  assert.equal(toMinor("499"), 49900);
  assert.equal(toMinor("499.5"), 49950);
  assert.equal(toMinor("19.99"), 1999);
  assert.equal(toMinor(" 0.10 "), 10);
  assert.equal(toMinor("1.005"), null); // more than two decimals is rejected, not rounded
  for (const junk of ["", "abc", "-5", "1,000", "1e3", "."]) assert.equal(toMinor(junk), null, junk);
});

test("addDays crosses month, year and leap-day boundaries", () => {
  assert.equal(addDays("2026-11-30", 1), "2026-12-01");
  assert.equal(addDays("2026-12-31", 1), "2027-01-01");
  assert.equal(addDays("2028-02-28", 1), "2028-02-29");
  assert.equal(addDays("2026-03-01", -1), "2026-02-28");
  assert.equal(addDays("2026-10-14", 60), "2026-12-13");
});

test("todayIn uses the business time zone, not the machine's", () => {
  const at = new Date("2026-10-14T20:00:00Z"); // 01:30 on the 15th in India
  assert.equal(todayIn("Asia/Kolkata", at), "2026-10-15");
  assert.equal(todayIn("UTC", at), "2026-10-14");
});

test("formatDate does not shift the day with the local zone", () => {
  assert.match(formatDate("2026-10-14", { day: "numeric", month: "short" }), /14/);
  assert.match(formatDate("2026-01-01", { day: "numeric", month: "short" }), /1/);
});

test("hour labels", () => {
  assert.equal(friendlyHour(0), "12 AM"); assert.equal(friendlyHour(9), "9 AM"); assert.equal(friendlyHour(12), "12 PM");
  assert.equal(friendlyHour(13), "1 PM"); assert.equal(friendlyHour(24), "12 AM");
  assert.equal(timeRange(10, 2), "10 AM – 12 PM");
});

test("small text helpers", () => {
  assert.equal(initials("Asha Rao"), "AR"); assert.equal(initials("  madonna "), "M"); assert.equal(initials(""), "?");
  assert.equal(pluralize(1, "job"), "1 job"); assert.equal(pluralize(2, "job"), "2 jobs"); assert.equal(pluralize(0, "hour"), "0 hours");
});

test("timeAgo understands SQLite and ISO timestamps", () => {
  const now = Date.parse("2026-10-14T10:00:00Z");
  assert.equal(timeAgo("2026-10-14 09:59:30", now), "just now");
  assert.equal(timeAgo("2026-10-14 09:40:00", now), "20 min ago");
  assert.equal(timeAgo("2026-10-14T07:00:00+00:00", now), "3 h ago");
  assert.equal(timeAgo("2026-10-12T10:00:00Z", now), "2 d ago");
  assert.equal(timeAgo(null, now), ""); assert.equal(timeAgo("garbage", now), "");
});
