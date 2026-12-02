// Matrix front end for Thomas's Claude assistants. Listens in one room for
// messages from one owner, turns voice messages into text with whisper.cpp
// and hands each message to `claude -p`. The room is one running
// conversation (one Claude session) until it has been quiet for a while or
// Thomas says "nieuw"; whether he answers in a thread or not does not matter.
import fs from "fs";
import path from "path";
import os from "os";
import crypto from "crypto";
import { spawn } from "child_process";

const env = name => {
  const v = process.env[name];
  if (!v) throw new Error(`${name} is not set`);
  return v;
};

const HS = env("BOT_HOMESERVER");
const ROOM = env("BOT_ROOM");
const OWNER = env("BOT_OWNER");
const TOKEN = fs.readFileSync(env("BOT_TOKEN_FILE"), "utf8").trim();
const STATE_DIR = env("BOT_STATE_DIR");
const CLAUDE = env("BOT_CLAUDE");
const TOOLS = JSON.parse(fs.readFileSync(env("BOT_ALLOWED_TOOLS_FILE"), "utf8"));
const SYSTEM_PROMPT = fs.readFileSync(env("BOT_SYSTEM_PROMPT"), "utf8");
const WHISPER = env("BOT_WHISPER");
const WHISPER_MODEL = env("BOT_WHISPER_MODEL");
const WHISPER_PROMPT = fs.readFileSync(env("BOT_WHISPER_PROMPT"), "utf8").replace(/\s+/g, " ").trim();
const FFMPEG = env("BOT_FFMPEG");
const NAME = env("BOT_NAME");
const REPORT_PREFIX = env("BOT_REPORT_PREFIX");
const REPORT_CONTEXT = env("BOT_REPORT_CONTEXT");
const REPORT_FROM_SELF = process.env.BOT_REPORT_FROM_SELF === "1";
const EXTRA_ARGS = (process.env.BOT_EXTRA_ARGS || "").split(/\s+/).filter(Boolean);
const PHOTO_DIR = process.env.BOT_PHOTO_DIR;

const IDLE_MS = 3 * 60 * 60 * 1000;
const RESET = /^\s*\/?(nieuw|nieuw gesprek|reset)[\s.!]*$/i;
const STATE_FILE = path.join(STATE_DIR, "state.json");
const enc = encodeURIComponent;

function loadState() {
  let s = {};
  try {
    s = JSON.parse(fs.readFileSync(STATE_FILE, "utf8"));
  } catch {}
  return { since: s.since ?? null, session: s.session ?? null, pending: s.pending ?? [], photos: s.photos ?? [] };
}

function saveState(state) {
  const tmp = STATE_FILE + ".tmp";
  fs.writeFileSync(tmp, JSON.stringify(state, null, 2));
  fs.renameSync(tmp, STATE_FILE);
}

async function api(method, p, body, { raw = false, timeoutMs = 60000 } = {}) {
  const r = await fetch(HS + p, {
    method,
    headers: { Authorization: `Bearer ${TOKEN}`, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (raw) {
    if (!r.ok) throw new Error(`${method} ${p}: ${r.status}`);
    return Buffer.from(await r.arrayBuffer());
  }
  const j = await r.json();
  if (!r.ok) throw new Error(`${method} ${p}: ${r.status} ${JSON.stringify(j)}`);
  return j;
}

const client = p => "/_matrix/client/v3" + p;

// Answers as a reply to Thomas's message; inside a thread when he wrote in one.
function reply(ev, text) {
  const rel = ev.content?.["m.relates_to"];
  const relates = rel?.rel_type === "m.thread"
    ? { rel_type: "m.thread", event_id: rel.event_id, is_falling_back: false, "m.in_reply_to": { event_id: ev.event_id } }
    : { "m.in_reply_to": { event_id: ev.event_id } };
  return api("PUT", client(`/rooms/${enc(ROOM)}/send/m.room.message/${crypto.randomUUID()}`),
    { msgtype: "m.text", body: text, "m.relates_to": relates });
}

async function typing(me, on) {
  try {
    await api("PUT", client(`/rooms/${enc(ROOM)}/typing/${enc(me)}`), on ? { typing: true, timeout: 120000 } : { typing: false });
  } catch {}
}

function run(cmd, args, { timeoutMs, cwd } = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, { cwd, stdio: ["ignore", "pipe", "pipe"] });
    let out = "";
    let err = "";
    const timer = setTimeout(() => child.kill("SIGTERM"), timeoutMs ?? 600000);
    child.stdout.on("data", d => (out += d));
    child.stderr.on("data", d => (err += d));
    child.on("error", reject);
    child.on("close", code => {
      clearTimeout(timer);
      code === 0 ? resolve(out) : reject(new Error(`${path.basename(cmd)} exited ${code}: ${err.slice(-1500)}`));
    });
  });
}

async function transcribe(content) {
  const [server, mediaId] = content.url.replace("mxc://", "").split("/");
  const audio = await api("GET", `/_matrix/client/v1/media/download/${enc(server)}/${enc(mediaId)}`, null, { raw: true });
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), `${NAME}-`));
  try {
    const input = path.join(dir, "voice");
    const wav = path.join(dir, "voice.wav");
    fs.writeFileSync(input, audio);
    await run(FFMPEG, ["-loglevel", "error", "-y", "-i", input, "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav]);
    const threads = String(Math.max(4, os.cpus().length - 4));
    const text = await run(WHISPER, ["-m", WHISPER_MODEL, "-l", "nl", "-nt", "-np", "-t", threads,
      "--prompt", WHISPER_PROMPT, "-f", wav]);
    return text.replace(/\s+/g, " ").trim();
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

const IMAGE_EXT = { "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic" };

async function savePhoto(ev) {
  const c = ev.content;
  const [server, mediaId] = c.url.replace("mxc://", "").split("/");
  const data = await api("GET", `/_matrix/client/v1/media/download/${enc(server)}/${enc(mediaId)}`, null, { raw: true });
  fs.mkdirSync(PHOTO_DIR, { recursive: true });
  const stamp = new Date(ev.origin_server_ts).toISOString().replace(/[:.]/g, "-");
  const file = path.join(PHOTO_DIR, `${stamp}${IMAGE_EXT[c.info?.mimetype] ?? ".jpg"}`);
  fs.writeFileSync(file, data);
  return file;
}

// The message Thomas replied to, when it is not already part of the conversation.
async function quotedMessage(ev) {
  const id = ev.content?.["m.relates_to"]?.["m.in_reply_to"]?.event_id;
  if (!id) return null;
  try {
    const q = await api("GET", client(`/rooms/${enc(ROOM)}/event/${enc(id)}`));
    return q.content?.body ? `${q.sender === OWNER ? "Thomas" : "Bot"}: ${q.content.body}` : null;
  } catch {
    return null;
  }
}

async function askClaude(state, text, context) {
  const now = Date.now();
  if (!state.session || now - state.session.last > IDLE_MS) state.session = { id: null, last: now };
  const parts = [];
  if (state.pending.length) {
    parts.push(`${REPORT_CONTEXT}\n` + state.pending.join("\n\n"));
  }
  if (context) parts.push(`Thomas reageert op dit bericht:\n${context}`);
  if (state.photos.length) parts.push(`Foto's van Thomas sinds je vorige beurt:\n${state.photos.join("\n")}`);
  parts.push(`Bericht van Thomas:\n${text}`);

  const args = ["-p", parts.join("\n\n---\n\n"), "--model", "sonnet", "--permission-mode", "dontAsk",
    "--output-format", "json", "--append-system-prompt", SYSTEM_PROMPT, ...EXTRA_ARGS];
  if (state.session.id) args.push("--resume", state.session.id);
  else args.push("--session-id", (state.session.id = crypto.randomUUID()));
  args.push("--allowedTools", ...TOOLS);

  const result = JSON.parse(await run(CLAUDE, args, { cwd: STATE_DIR, timeoutMs: 900000 }));
  if (result.session_id) state.session.id = result.session_id;
  state.session.last = Date.now();
  state.pending = [];
  state.photos = [];
  saveState(state);
  return (result.result || "").trim() || "(geen antwoord)";
}

async function handle(state, me, ev) {
  const c = ev.content || {};
  if (c["m.relates_to"]?.rel_type === "m.replace") return;

  let text;
  if (c.msgtype === "m.text") text = (c.body || "").replace(/^(> .*\n)+\n?/, "").trim();
  else if (c.msgtype === "m.audio" && c.url) {
    await typing(me, true);
    try {
      text = await transcribe(c);
    } catch (e) {
      await reply(ev, `Ik kon het spraakbericht niet omzetten: ${e.message}`);
      return;
    }
    await reply(ev, `Verstaan: "${text || "(niets)"}"`);
  } else if (c.msgtype === "m.image" && c.url && PHOTO_DIR) {
    try {
      state.photos = [...state.photos, await savePhoto(ev)];
      saveState(state);
    } catch (e) {
      await reply(ev, `Ik kon de foto niet opslaan: ${e.message}`);
      return;
    }
    // A caption arrives in body, next to filename; without one, body is the filename.
    const caption = c.filename && c.body !== c.filename ? c.body.trim() : "";
    if (!caption) {
      await reply(ev, `Foto ontvangen (${state.photos.length}). Stuur er een bericht achteraan als je klaar bent.`);
      return;
    }
    text = caption;
  } else return;
  if (!text) return;

  if (RESET.test(text)) {
    state.session = null;
    saveState(state);
    await reply(ev, "Nieuw gesprek. Waar kan ik mee helpen?");
    return;
  }

  await typing(me, true);
  try {
    const answer = await askClaude(state, text, await quotedMessage(ev));
    await reply(ev, answer);
  } catch (e) {
    console.error(e);
    await reply(ev, `Er ging iets mis: ${e.message.slice(0, 500)}`);
  } finally {
    await typing(me, false);
  }
}

// Reports come from a timer that posts as this bot, without a reply relation;
// the mailbot's triage used to post as the owner, so it matches on prefix alone.
function isReport(ev, me) {
  if (!(ev.content?.body || "").startsWith(REPORT_PREFIX)) return false;
  return !REPORT_FROM_SELF || (ev.sender === me && !ev.content?.["m.relates_to"]);
}

async function main() {
  fs.mkdirSync(STATE_DIR, { recursive: true });
  const state = loadState();
  const { user_id: me } = await api("GET", client("/account/whoami"));
  // Accepts a pending invite, and is a no-op once joined.
  await api("POST", client(`/join/${enc(ROOM)}`), {});
  const filter = JSON.stringify({
    room: { rooms: [ROOM], timeline: { limit: 50, types: ["m.room.message"] }, state: { types: [] }, ephemeral: { types: [] }, account_data: { types: [] } },
    presence: { types: [] },
    account_data: { types: [] },
  });

  // Starting without a sync token: skip the backlog, answer only what comes next.
  if (!state.since) {
    const first = await api("GET", client(`/sync?timeout=0&filter=${enc(filter)}`));
    state.since = first.next_batch;
    saveState(state);
  }
  console.log(`${NAME} ${me} listening in ${ROOM} for ${OWNER}`);

  for (;;) {
    let sync;
    try {
      sync = await api("GET", client(`/sync?timeout=30000&since=${enc(state.since)}&filter=${enc(filter)}`), null, { timeoutMs: 90000 });
    } catch (e) {
      console.error("sync failed:", e.message);
      await new Promise(r => setTimeout(r, 10000));
      continue;
    }
    if (sync.rooms?.invite?.[ROOM]) await api("POST", client(`/join/${enc(ROOM)}`), {});
    for (const ev of sync.rooms?.join?.[ROOM]?.timeline?.events || []) {
      if (ev.type !== "m.room.message") continue;
      if (isReport(ev, me)) {
        state.pending = [...state.pending, ev.content.body].slice(-3);
        continue;
      }
      if (ev.sender === OWNER) await handle(state, me, ev);
    }
    state.since = sync.next_batch;
    saveState(state);
  }
}

main().catch(e => {
  console.error(e);
  process.exit(1);
});
