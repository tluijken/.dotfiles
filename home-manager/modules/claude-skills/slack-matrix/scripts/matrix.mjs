import fs from "fs";
import os from "os";
import crypto from "crypto";

const HS = "https://chat.luijken.dev";
const TOKEN_FILE = process.env.MATRIX_TOKEN_FILE || `${os.homedir()}/.config/sops-nix/secrets/matrix-werk`;
const token = fs.readFileSync(TOKEN_FILE, "utf8").trim();

async function api(method, path, body) {
  const r = await fetch(HS + "/_matrix/client/v3" + path, {
    method,
    headers: { Authorization: `Bearer ${token}`, "content-type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const j = await r.json();
  if (!r.ok) throw new Error(`${method} ${path}: ${r.status} ${JSON.stringify(j)}`);
  return j;
}

const enc = encodeURIComponent;
const day = ts => new Date(ts).toISOString().replace("T", " ").slice(0, 16);
const line = e => `${day(e.origin_server_ts)} | ${e.event_id} | ${e.sender} | ${(e.content?.body ?? "").replace(/\n/g, " / ")}` +
  (e.content?.["m.relates_to"]?.rel_type === "m.thread" ? ` [thread ${e.content["m.relates_to"].event_id}]` : "");

async function roomName(id) {
  for (const type of ["m.room.name", "m.room.canonical_alias"]) {
    try {
      const s = await api("GET", `/rooms/${enc(id)}/state/${type}`);
      if (s.name || s.alias) return s.name || s.alias;
    } catch {}
  }
  return "(no name)";
}

async function rooms() {
  const { joined_rooms } = await api("GET", "/joined_rooms");
  return Promise.all(joined_rooms.map(async id => ({ id, name: await roomName(id) })));
}

async function resolve(room) {
  if (room.startsWith("!")) return room;
  const hits = (await rooms()).filter(r => r.name.toLowerCase().includes(room.toLowerCase()));
  if (hits.length !== 1) throw new Error(`room "${room}" matches ${hits.length}: ${hits.map(r => r.name).join(", ")}`);
  return hits[0].id;
}

const stdin = () => fs.readFileSync(0, "utf8").trim();

const COMMANDS = {
  async whoami() {
    console.log(JSON.stringify(await api("GET", "/account/whoami")));
  },
  async rooms() {
    for (const r of (await rooms()).sort((a, b) => a.name.localeCompare(b.name))) console.log(`${r.id} | ${r.name}`);
  },
  async messages(room, limit = "30") {
    const id = await resolve(room);
    const { chunk } = await api("GET", `/rooms/${enc(id)}/messages?dir=b&limit=${Number(limit)}&filter=${enc(JSON.stringify({ types: ["m.room.message"] }))}`);
    for (const e of chunk.reverse()) console.log(line(e));
  },
  async search(term, room) {
    const filter = room ? { rooms: [await resolve(room)] } : {};
    const res = await api("POST", "/search", { search_categories: { room_events: { search_term: term, order_by: "recent", filter } } });
    for (const r of res.search_categories.room_events.results ?? []) console.log(`${r.result.room_id} | ${line(r.result)}`);
  },
  async send(room, thread) {
    const id = await resolve(room);
    const content = { msgtype: "m.text", body: stdin() };
    if (thread) content["m.relates_to"] = { rel_type: "m.thread", event_id: thread, is_falling_back: true, "m.in_reply_to": { event_id: thread } };
    const { event_id } = await api("PUT", `/rooms/${enc(id)}/send/m.room.message/${crypto.randomUUID()}`, content);
    console.log(`sent ${event_id} to ${id}`);
  },
  async dm(user) {
    const { room_id } = await api("POST", "/createRoom", { is_direct: true, invite: [user], preset: "trusted_private_chat" });
    console.log(room_id);
  },
};

const [cmd, ...args] = process.argv.slice(2);
if (!COMMANDS[cmd]) {
  console.error("usage: matrix.mjs whoami | rooms | messages ROOM [LIMIT] | search TERM [ROOM] | send ROOM [THREAD_EVENT_ID] < body | dm USER_ID");
  process.exit(1);
}
await COMMANDS[cmd](...args);
