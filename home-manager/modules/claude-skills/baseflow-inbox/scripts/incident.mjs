// Incident reports in the ISO "Incident Reports" folder on the Baseflow shared
// drive, and new rows in the KAVI register, through the iso27001 service
// account. Every command is confined to those two places, because the caller
// acts on untrusted mail; existing KAVI rows are never rewritten.
import fs from "node:fs";
import crypto from "node:crypto";
import os from "node:os";

const FOLDER = "1xsQpEC0h5-9t1jBUOccZVijLX4NspXps";
const KAVI = "https://sheets.googleapis.com/v4/spreadsheets/1wlQ_P5ommTu206C6xRjlD7KCgdDmbnlUfNGUtoJqeAM/values/";
const KAVI_COLUMNS = [
  "Herkomst", "Type (KAVI)", "Omschrijving", "Verantwoordelijke", "Deadline", "Status", "RCA?",
  "Oorzaakanalyse", "Corrigerende maatregel", "Preventieve maatregel", "Evaluatie/doeltreffendheid",
  "Impact (BIV)", "Datum review",
];
const DRIVE = "https://www.googleapis.com/drive/v3";
const KEY_FILE = process.env.INCIDENT_SA_FILE || `${os.homedir()}/.config/sops-nix/secrets/iso27001-service-account`;

function die(msg) {
  console.error(msg);
  process.exit(1);
}

async function token() {
  const sa = JSON.parse(fs.readFileSync(KEY_FILE, "utf8"));
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString("base64url");
  const now = Math.floor(Date.now() / 1000);
  const unsigned = `${b64({ alg: "RS256", typ: "JWT" })}.${b64({
    iss: sa.client_email,
    scope: "https://www.googleapis.com/auth/drive",
    aud: sa.token_uri,
    iat: now,
    exp: now + 3600,
  })}`;
  const sig = crypto.sign("RSA-SHA256", Buffer.from(unsigned), sa.private_key).toString("base64url");
  const res = await fetch(sa.token_uri, {
    method: "POST",
    body: new URLSearchParams({ grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer", assertion: `${unsigned}.${sig}` }),
  });
  const json = await res.json();
  if (!json.access_token) die(`token: ${JSON.stringify(json)}`);
  return json.access_token;
}

const auth = { Authorization: `Bearer ${await token()}` };

async function call(url, init = {}) {
  const res = await fetch(url, { ...init, headers: { ...auth, ...(init.headers || {}) } });
  const text = await res.text();
  if (!res.ok) die(`${res.status} ${url}\n${text}`);
  return text;
}

async function reports() {
  const q = encodeURIComponent(`'${FOLDER}' in parents and trashed=false and mimeType='application/vnd.google-apps.document'`);
  const json = JSON.parse(await call(
    `${DRIVE}/files?q=${q}&supportsAllDrives=true&includeItemsFromAllDrives=true&orderBy=modifiedTime desc&pageSize=200&fields=files(id,name,modifiedTime)`,
  ));
  return json.files;
}

async function ownReport(id) {
  const file = JSON.parse(await call(`${DRIVE}/files/${encodeURIComponent(id)}?supportsAllDrives=true&fields=id,name,parents,mimeType`));
  if (!file.parents?.includes(FOLDER) || file.mimeType !== "application/vnd.google-apps.document") {
    die(`${id} is not an incident report in the Incident Reports folder`);
  }
  return file;
}

const stdin = () => fs.readFileSync(0, "utf8");
const url = (id) => `https://docs.google.com/document/d/${id}/edit`;
const [cmd, ...args] = process.argv.slice(2);

switch (cmd) {
  case "list":
    for (const f of await reports()) console.log(`${f.id} | ${f.modifiedTime.slice(0, 10)} | ${f.name}`);
    break;

  case "show": {
    const [id] = args;
    if (!id) die("usage: show ID");
    await ownReport(id);
    console.log(await call(`${DRIVE}/files/${id}/export?mimeType=text%2Fplain`));
    break;
  }

  case "create": {
    const name = args.join(" ").trim();
    if (!name) die("usage: create NAME  (HTML body on stdin)");
    if ((await reports()).some((f) => f.name === name)) die(`a report named "${name}" already exists`);
    const html = stdin();
    const boundary = `b${crypto.randomUUID()}`;
    const body =
      `--${boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n` +
      JSON.stringify({ name, parents: [FOLDER], mimeType: "application/vnd.google-apps.document" }) +
      `\r\n--${boundary}\r\nContent-Type: text/html; charset=UTF-8\r\n\r\n${html}\r\n--${boundary}--`;
    const file = JSON.parse(await call(
      "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&supportsAllDrives=true&fields=id",
      { method: "POST", headers: { "Content-Type": `multipart/related; boundary=${boundary}` }, body },
    ));
    console.log(`${file.id} | ${url(file.id)}`);
    break;
  }

  case "append": {
    const [id] = args;
    if (!id) die("usage: append ID  (text on stdin)");
    await ownReport(id);
    const text = stdin().replace(/\s+$/, "");
    await call(`https://docs.googleapis.com/v1/documents/${id}:batchUpdate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requests: [{ insertText: { endOfSegmentLocation: {}, text: `\n${text}\n` } }] }),
    });
    console.log(`${id} | ${url(id)}`);
    break;
  }

  case "replace": {
    const [id, from, to] = args;
    if (!id || !from || to === undefined) die("usage: replace ID OLD NEW");
    await ownReport(id);
    const res = JSON.parse(await call(`https://docs.googleapis.com/v1/documents/${id}:batchUpdate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ requests: [{ replaceAllText: { containsText: { text: from, matchCase: true }, replaceText: to } }] }),
    }));
    console.log(`${res.replies?.[0]?.replaceAllText?.occurrencesChanged || 0} replaced | ${url(id)}`);
    break;
  }

  case "kavi": {
    const rows = JSON.parse(await call(`${KAVI}${encodeURIComponent("KAVI!A4:N1000")}`)).values || [];
    const used = rows.filter((r) => r.some((c) => c?.trim()));
    if (!args.length) {
      for (const r of used.slice(-5)) console.log(r.join(" | "));
      break;
    }
    if (args[0] !== "add") die("usage: kavi | kavi add  (JSON object on stdin, keys: " + KAVI_COLUMNS.join(", ") + ")");
    const entry = JSON.parse(stdin());
    const unknown = Object.keys(entry).filter((k) => !KAVI_COLUMNS.includes(k));
    if (unknown.length) die(`unknown columns: ${unknown.join(", ")}`);
    const nr = Math.max(0, ...used.map((r) => parseInt(r[0], 10)).filter(Number.isFinite)) + 1;
    const row = [String(nr), ...KAVI_COLUMNS.map((c) => String(entry[c] ?? ""))];
    const target = `KAVI!A${4 + used.length}:N${4 + used.length}`;
    await call(`${KAVI}${encodeURIComponent(target)}?valueInputOption=RAW`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values: [row] }),
    });
    console.log(`KAVI #${nr} | ${target}`);
    break;
  }

  default:
    die("commands: list | show ID | create NAME (HTML on stdin) | append ID (text on stdin) | replace ID OLD NEW | kavi [add]");
}
