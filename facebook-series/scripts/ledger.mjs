// Usage: npm run ledger -- key=value ...
// Inserts or updates one row of usage/ledger.csv, keyed by "day".
// Unknown keys are rejected so the columns stay consistent across runs.
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const COLUMNS = [
  "day",
  "date",
  "topic",
  "session_id",
  "model",
  "input_tokens",
  "output_tokens",
  "cache_read_tokens",
  "cache_write_tokens",
  "cost_usd",
  "elevenlabs_credits",
  "higgsfield_credits",
  "images_generated",
  "web_searches",
  "video_seconds",
  "render_seconds",
  "post_request_id",
  "status",
  "notes",
  "style",
];

const csvCell = (value) => {
  const s = String(value ?? "");
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

const parseLine = (line) => {
  const cells = [];
  let cur = "";
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"' && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else if (ch === '"') quoted = false;
      else cur += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") {
      cells.push(cur);
      cur = "";
    } else cur += ch;
  }
  cells.push(cur);
  return cells;
};

export const upsertRow = (csvText, updates) => {
  const lines = csvText.trim() ? csvText.trim().split("\n") : [COLUMNS.join(",")];
  const rows = lines.slice(1).map((l) => Object.fromEntries(parseLine(l).map((v, i) => [COLUMNS[i], v])));
  const existing = rows.find((r) => r.day === updates.day);
  if (existing) Object.assign(existing, updates);
  else rows.push(updates);
  rows.sort((a, b) => String(a.day).localeCompare(String(b.day)));
  return [COLUMNS.join(","), ...rows.map((r) => COLUMNS.map((c) => csvCell(r[c])).join(","))].join("\n") + "\n";
};

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const file = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "usage", "ledger.csv");
  const updates = {};
  for (const arg of process.argv.slice(2)) {
    const eq = arg.indexOf("=");
    const key = arg.slice(0, eq);
    if (eq < 1 || !COLUMNS.includes(key)) {
      console.error(`Unknown or malformed field "${arg}". Allowed: ${COLUMNS.join(", ")}`);
      process.exit(1);
    }
    updates[key] = arg.slice(eq + 1);
  }
  if (!updates.day) {
    console.error("day=NN is required");
    process.exit(1);
  }
  updates.day = updates.day.padStart(2, "0");
  writeFileSync(file, upsertRow(existsSync(file) ? readFileSync(file, "utf8") : "", updates));
  console.log(`ledger updated for day ${updates.day}`);
}
