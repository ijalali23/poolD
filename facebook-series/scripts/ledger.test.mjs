import assert from "node:assert/strict";
import { test } from "node:test";
import { COLUMNS, upsertRow } from "./ledger.mjs";

test("upsertRow creates the header and a row", () => {
  const csv = upsertRow("", { day: "01", topic: "Medicare, explained" });
  const [header, row] = csv.trim().split("\n");
  assert.equal(header, COLUMNS.join(","));
  assert.ok(row.startsWith('01,,"Medicare, explained"'));
});

test("upsertRow merges into an existing day instead of duplicating it", () => {
  let csv = upsertRow("", { day: "02", status: "rendered" });
  csv = upsertRow(csv, { day: "01", status: "posted" });
  csv = upsertRow(csv, { day: "02", cost_usd: "0.42", notes: 'said "hi"' });
  const lines = csv.trim().split("\n");
  assert.equal(lines.length, 3);
  assert.ok(lines[1].startsWith("01,"));
  assert.ok(lines[2].includes("0.42") && lines[2].includes("rendered") && lines[2].includes('"said ""hi"""'));
});
