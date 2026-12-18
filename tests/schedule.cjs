const fs = require("node:fs"),
  vm = require("node:vm"),
  assert = require("node:assert/strict");
const context = {
  controls: () => "[filters]",
  listing: (rows) => rows.map((r) => r.start).join(","),
};
vm.runInNewContext(fs.readFileSync("static/schedule.js", "utf8"), context);
const rows = [
  ["a", 2, 50],
  ["a", 1, 60],
  ["b", 1, 30],
  ["a", 1, 40],
  ["a", 1, 20, "draft"],
  ["a", 1, 10, "off"],
].map(([day, hall, start, status = "live"]) => ({ day, hall, start, status }));
assert.equal(context.schedulePage(rows, "a", 1), "[filters]40,60");
assert.equal(context.schedulePage(rows, "a", 0), "[filters]40,50,60");
assert.equal(context.schedulePage(rows), "[filters]40,50,60,30");
assert.equal(context.schedulePage(rows, "b", 2), "[filters]");
console.log("Schedule filters OK");
