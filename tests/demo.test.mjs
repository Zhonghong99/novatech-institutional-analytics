import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { buildDataset, csv } from "../scripts/build-demo.mjs";

const data = buildDataset();
const sum = (rows, column) => rows.reduce((total, row) => total + row[column], 0);

test("the public data file reproduces from the existing CSVs", () => {
  const written = JSON.parse(readFileSync(new URL("../docs/demo/data.json", import.meta.url)));
  assert.deepEqual(written, data);
  assert.equal(data.months.length, 22);
  assert.equal(data.accounts.length, 49);
  assert.equal(data.bills.length, 504);
});

test("published profit and trading match between product and billing views", () => {
  for (const month of data.months) {
    const trades = data.trades.filter((row) => row[0] === month);
    const bills = data.bills.filter((row) => row[0] === month);
    assert.equal(sum(trades, 3), sum(bills, 2), month);
    assert.equal(sum(trades, 4), sum(bills, 7), month);
    assert.equal(sum(trades, 5), sum(bills, 8), month);
  }
  assert.equal(sum(data.trades, 3), 186_231_995);
  assert.equal(sum(data.trades, 4), 99_018_055_000);
  assert.equal(sum(data.bills.filter((r) => r[0].startsWith("2026")), 6), 84_720_305);
});

test("Customer 15's two accounts reproduce the before-and-after example", () => {
  const accounts = new Set(data.accounts.filter((account) => account.customer === "CL-015").map((a) => a.id));
  const rows = data.bills.filter(([month, account]) => month === "2026-05" && accounts.has(account));
  assert.equal(rows.length, 2);
  assert.equal(sum(rows, 2), 43_375);
  assert.equal(sum(rows, 3), 0);
  assert.equal(sum(rows, 4), 0);
  assert.equal(sum(rows, 5), 44_506);
  assert.equal(sum(rows, 6), -1_131);
});

test("the last day of each month determines closing balance and active customers", () => {
  const current = data.snapshots.filter(([month]) => month === "2026-10");
  const customers = new Set(current.filter((row) => row[3]).map(([, id]) => data.accounts.find((a) => a.id === id).customer));
  assert.equal(sum(current, 2), 34_687_316_024);
  assert.equal(customers.size, 14);
  const activeTarget = data.scores.find((s) => s.metric === "Active Clients" && s.period === "18 Months");
  assert.equal(activeTarget.actual, customers.size);
});

test("CSV loading preserves blank values, negative money and quoted commas", () => {
  assert.deepEqual(csv('name,amount,last\n"Account, Inc.",-100.00,\n'), [{ name: "Account, Inc.", amount: "-100.00", last: "" }]);
});
