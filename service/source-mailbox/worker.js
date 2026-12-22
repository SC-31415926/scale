// The mailbox for private copies of papers: where the graph explorer leaves the PDF and page text of a paper its
// contributor agreed to have kept, until the maintainers' computer collects them (scaleweb/mailbox.py) and empties it.
// The explorer is a static page and that computer sits behind a university's network, so neither can reach the other;
// both reach this. Nothing here is public: a paper goes in with a GitHub sign-in and comes out only with the key.
//
// Bindings (README.md): BUCKET, a private R2 bucket; MAILBOX_KEY, a secret of 32 characters or more; ALLOWED_ORIGINS,
// the explorer's origins; ACCEPT, "open" (the default: only a paper Crossref records under a Creative Commons licence)
// or "any" (once the maintainers know they may receive the others).
const MAX_BYTES = 45 * 2 ** 20, MAX_WAITING = 50;
const PARTS = { "paper.pdf": "application/pdf", "pages.txt": "text/plain; charset=utf-8", "meta.json": "application/json" };
const FIELDS = { doi: 300, title: 1000, year: 10, venue: 500, authors: 20000, source_id: 300, slug: 100, schema_version: 20, agreed_to: 1000 };
const allowed = (env) => (env.ALLOWED_ORIGINS || "").split(",").map((s) => s.trim().replace(/\/$/, "")).filter(Boolean);
const accepts = (env) => (env.ACCEPT === "any" ? "any" : "open");
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sha256 = async (bytes) => hex(await crypto.subtle.digest("SHA-256", bytes));

async function hasKey(request, env) {              // compared by digest, so that the time taken says nothing of the key
  if (!env.MAILBOX_KEY || env.MAILBOX_KEY.length < 32) return false;
  const enc = new TextEncoder(), given = (request.headers.get("authorization") || "").replace(/^Bearer /, "");
  return (await sha256(enc.encode(given))) === (await sha256(enc.encode(env.MAILBOX_KEY)));
}

// The Creative Commons licence Crossref records for the DOI's published text, in force today; "" when there is none
export async function openLicence(doi, today = new Date().toISOString().slice(0, 10)) {
  const r = await fetch(`https://api.crossref.org/works/${encodeURIComponent(doi)}`, { headers: { Accept: "application/json", "User-Agent": "scale-source-mailbox" } });
  if (!r.ok) return "";
  const lics = (await r.json()).message?.license || [];
  const start = (l) => ((l.start?.["date-parts"] || [[]])[0] || []).map((n) => String(n).padStart(2, "0")).join("-");
  return lics.filter((l) => ["vor", "unspecified", undefined].includes(l["content-version"]) && start(l) <= today)
    .map((l) => String(l.URL || "")).find((u) => /creativecommons\.org\//i.test(u)) || "";
}

async function receive(request, env) {
  if (Number(request.headers.get("content-length") || 0) > MAX_BYTES) return [413, "the paper is too large (45 MB at most)"];
  const token = (request.headers.get("authorization") || "").replace(/^Bearer /, "");
  const who = token ? await fetch("https://api.github.com/user", { headers: { Authorization: `Bearer ${token}`,
    Accept: "application/vnd.github+json", "User-Agent": "scale-source-mailbox" } }) : null;
  const login = who?.ok ? String((await who.json()).login || "").toLowerCase() : "";
  if (!/^[a-z0-9-]{1,39}$/.test(login)) return [401, "sign in with GitHub first"];
  let form;
  try { form = await request.formData(); } catch { return [400, "not a paper"]; }
  const pdf = form.get("pdf"), text = form.get("text");
  let given;
  try { given = JSON.parse(form.get("meta")); } catch { return [400, "its details are not readable"]; }
  if (!given || typeof given !== "object" || typeof pdf === "string" || !pdf || typeof text !== "string") return [400, "a paper is its PDF, its page text and its details"];
  if (pdf.size + text.length > MAX_BYTES) return [413, "the paper is too large (45 MB at most)"];
  if (given.agreed !== true) return [403, "its contributor did not agree to a private copy"];
  const bytes = await pdf.arrayBuffer();
  if (new TextDecoder("latin1").decode(bytes.slice(0, 1024)).indexOf("%PDF-") < 0) return [415, "not a PDF"];
  const meta = {};
  for (const [k, max] of Object.entries(FIELDS)) {
    const v = given[k];
    if (k === "authors") meta[k] = Array.isArray(v) ? v.filter((x) => typeof x === "string").map((x) => x.slice(0, 200)).slice(0, 500) : [];
    else if (typeof v === "string" || typeof v === "number") meta[k] = typeof v === "string" ? v.slice(0, max) : v;
  }
  const licence = meta.doi ? await openLicence(meta.doi) : "";
  if (accepts(env) === "open" && !licence) return [403, "only open access papers are kept for now"];
  const sha = await sha256(bytes), at = `papers/${login}/${sha}/`;
  const waiting = await env.BUCKET.list({ prefix: `papers/${login}/`, limit: 1000 });
  if (waiting.objects.filter((o) => o.key.endsWith("/meta.json")).length >= MAX_WAITING) return [429, "too many of your papers are waiting to be collected; try again tomorrow"];
  await env.BUCKET.put(at + "paper.pdf", bytes);
  await env.BUCKET.put(at + "pages.txt", text);
  // last, so that a paper with its details is a whole one
  await env.BUCKET.put(at + "meta.json", JSON.stringify({ ...meta, licence, pdf_sha256: sha, text_sha256: await sha256(new TextEncoder().encode(text)), github: login, agreed_at: new Date().toISOString() }));
  return [201, { kept: sha }];
}

async function collect(request, env, path) {
  if (!(await hasKey(request, env))) return new Response("no", { status: 401 });
  if (path === "/papers" && request.method === "GET") {
    const papers = [];
    let cursor;
    do {
      const page = await env.BUCKET.list({ prefix: "papers/", cursor });
      papers.push(...page.objects.filter((o) => o.key.endsWith("/meta.json")).map((o) => o.key.slice("papers/".length, -"/meta.json".length)));
      cursor = page.truncated ? page.cursor : undefined;
    } while (cursor);
    return Response.json({ papers });
  }
  const m = path.match(/^\/papers\/([a-z0-9-]{1,39}\/[0-9a-f]{64})(?:\/(paper\.pdf|pages\.txt|meta\.json))?$/);
  if (!m) return new Response("not found", { status: 404 });
  if (request.method === "DELETE" && !m[2]) {
    await env.BUCKET.delete(Object.keys(PARTS).map((p) => `papers/${m[1]}/${p}`));
    return new Response(null, { status: 204 });
  }
  const o = request.method === "GET" && m[2] ? await env.BUCKET.get(`papers/${m[1]}/${m[2]}`) : null;
  return o ? new Response(o.body, { headers: { "Content-Type": PARTS[m[2]], "Cache-Control": "no-store" } }) : new Response("not found", { status: 404 });
}

export default {
  async fetch(request, env) {
    const path = new URL(request.url).pathname, origin = request.headers.get("origin") || "";
    const cors = allowed(env).includes(origin) ? { "Access-Control-Allow-Origin": origin, Vary: "Origin",
      "Access-Control-Allow-Methods": "GET, POST", "Access-Control-Allow-Headers": "authorization", "Access-Control-Max-Age": "600" } : null;
    if (request.method === "OPTIONS") return new Response(null, { status: cors ? 204 : 403, headers: cors || {} });
    if (path === "/" && request.method === "GET") return Response.json({ accepts: accepts(env) }, { headers: cors || {} });
    if (path === "/papers" && request.method === "POST") {
      if (!cors) return new Response("not from here", { status: 403 });
      let status, out;
      try { [status, out] = await receive(request, env); } catch { [status, out] = [502, "the mailbox could not take it"]; }
      return Response.json(typeof out === "string" ? { error: out } : out, { status, headers: cors });
    }
    return path.startsWith("/papers") ? collect(request, env, path) : new Response("not found", { status: 404 });
  },
};
