// Client for the HeritageRec server (server/app.py). Every number the interface shows comes through here or
// from a result file the ledger lists; nothing is computed or typed in on this side.

export type Labels = Partial<Record<"en" | "hi" | "kn", string>>;

export interface NodeCard {
  id: string;
  kind: "document" | "entity" | "connector" | "period";
  type: string | null;
  labels: Labels;
  degree: number;
  hub: boolean;
  community: number | null;
  documents: number;
  lat?: number;
  lon?: number;
  image?: ImageRef;
  portrait?: Portrait;
}

export interface ImageRef {
  thumb: string;
  full: string;
  width: number | null;
  height: number | null;
  licence: string;
  credit: string;
  page: string | null;
  source: string;
  // A Commons photograph of an entity (decision 0034): what it shows, and its own author and licence.
  of?: string;
  of_labels?: Labels;
  artist?: string;
  licence_name?: string;
  restrictions?: string;
}

/** What a document's data portrait draws: its place (from the entity it is about) and its centuries, when recorded. */
export interface Portrait {
  centuries: number[];
  lat?: number;
  lon?: number;
  place?: string;
}

export interface GraphEdge {
  source: string;
  target: string;
  relation: string;
  relation_label: string;
  layer: string;
  revision: string;
}

export interface Bundle {
  relation: string;
  relation_label: string;
  direction: "in" | "out";
  kind: NodeCard["kind"];
  count: number;
  sample: NodeCard[];
}

export interface EgoView {
  center: string;
  budget: number;
  nodes: NodeCard[];
  edges: GraphEdge[];
  bundles: Bundle[];
  neighbours: number;
  shown: number;
  center_is_hub: boolean;
  ring?: Record<string, number>;
  second_ring?: number;
}

export interface Community {
  id: number;
  size: number;
  documents: number;
  entities: number;
  placed: number;
  label: string | null;
  top: string[];
  // Decision 0035: its three most connected members' names, what it holds, and where it lies.
  top_labels?: string[];
  composition?: Partial<Record<"built" | "people" | "culture" | "other" | "documents", number>>;
  centre?: [number, number] | null;
  spread?: "regional" | "across India" | "too few placed";
}

export interface Overview {
  min_size: number;
  communities: Community[];
  links: { a: number; b: number; edges: number }[];
  others: { communities: number; nodes: number };
  hubs: string[];
}

export interface PathView {
  from: string;
  to: string;
  through_hubs: boolean | null;
  length: number | null;
  paths: { nodes: NodeCard[]; edges: GraphEdge[] }[];
}

export interface Place {
  id: string;
  lat: number;
  lon: number;
  type: string | null;
  labels: Labels;
  hub: boolean;
  documents: number;
  centuries: number[];
}

export interface Shared {
  node: NodeCard;
  members: string[];
}

export interface NearView {
  point: { lat: number; lon: number };
  places: (NodeCard & { distance_km: number })[];
  links: GraphEdge[];
  shared: Shared[];
  shared_edges: GraphEdge[];
  periods: Shared[];
  documents_about_several: Shared[];
  documents_per_place: Record<string, number>;
  photos: (NodeCard & { about: string })[];
}

export interface Word {
  word: string;
  match: boolean;
}

export interface SearchResult {
  rank: number;
  doc_id: string;
  score: number;
  best_passage: string;
  title: string | null;
  source: string | null;
  doc_type: string | null;
  language: string;
  snippet: Word[] | null;
  image?: ImageRef;
  portrait?: Portrait;
}

export interface SearchView {
  system: "bm25" | "bm25_rm3";
  language: string;
  query: string;
  detected: { language: string; letters_by_script: Record<string, number> };
  settings: Record<string, Record<string, number>>;
  passages_retrieved: number;
  passage_depth: number;
  results: SearchResult[];
  linked: Linked;
  top_match: { query_words: number; in_best_passage: number; missing: string[] } | null;
}

export interface Linked {
  mentions: { text: string; method: "exact" | "romanised" | "fuzzy"; score: number; candidates: NodeCard[] }[];
  seeds: Record<string, number>;
}

export interface TermPart {
  term: string;
  multiplier: number;
  bm25_weight: number;
  contribution: number;
}

export interface Explanation {
  system: string;
  language: string;
  doc_id: string;
  query_tokens: string[];
  terms: { term: string; multiplier: number }[];
  rank: number | null;
  passages_in_document: number | null;
  passages_retrieved: { passage: string; score: number }[];
  passage_depth: number;
  winner: null | {
    passage: string;
    score: number;
    terms: TermPart[];
    check: { recomputed: number; lucene: number; matches: boolean };
    text?: Word[];
  };
  note?: string;
}

export interface GraphRank {
  seeds: NodeCard[];
  settings: { restart: number; hub_power: number; decision: string };
  results: { rank: number; score: number; document: NodeCard; path: PathView | null }[];
  walk_spends_time_at: { node: NodeCard; share: number }[];
}

export interface RingBand {
  ring: number;
  total: number;
  places?: NodeCard[];
  documents?: (NodeCard & { place: NodeCard })[];
}

export interface Rings {
  resolution: number;
  rings: RingBand[];
  places?: NodeCard[];
}

export interface DocumentView {
  id: string;
  title: string;
  language: string;
  doc_type: string;
  source: string;
  url: string;
  licence: string;
  period_start: number | null;
  period_end: number | null;
  fetched_at: string;
  sha256: string;
  raw_ref: string;
  words: number;
  passages: number;
  entities: NodeCard[];
  in_graph: boolean;
  image?: ImageRef;
  portrait?: Portrait;
  get_it: { label: string; url: string }[];
}

export interface PartStatus {
  status: "ok" | "missing" | "evaluated offline" | "not built yet";
  reason?: string;
  fix?: string;
  see?: string;
  [key: string]: unknown;
}

export interface Health {
  corpus: PartStatus;
  graph: PartStatus;
  keyword: PartStatus;
  planned: Record<string, PartStatus>;
}

/** A share with its Wilson 95% interval, as the result files write it. */
export interface Share {
  k?: number;
  n?: number;
  share: number | null;
  ci95: [number, number] | null;
}

/** The test-split findings (`results/benchmark/findings_test_v1.json`, written by src/benchmark/findings.py; the
 * README's results section is generated from the same file). */
export interface Findings {
  split: string;
  primary: {
    hypothesis: string;
    statement: string;
    system: string;
    baseline: string;
    measure: string;
    queries: number;
    difference: number;
    ci95?: [number, number];
    groups?: [number, number];
    p_holm: number;
    verdict: string;
  }[];
  systems: { run: string; name: string; family: string; ndcg: number; ndcg_ci: [number, number]; recall: number; recall_ci: [number, number] }[];
  secondary: { key: string; statement: string; result: string; source: string }[];
  judging: { pairs: number; runs: number; cost_usd: number; models: string[] };
}

/** The interim report (`results/interim/checkpoint_v1.json`, written by src/benchmark/interim.py). A part that is
 * not available yet is null; `sources` names the file it waits for. */
export interface InterimReport {
  label: string;
  generated: string;
  commit: string;
  sources: Record<string, string>;
  available: Record<string, boolean>;
  snapshot: { snapshot: { records: number; sha256: string }; records_by_language?: Record<string, number> } | null;
  graph: { stats: { nodes: number; edges: number } } | null;
  queries: {
    queries: number;
    by_split: Record<string, number>;
    linkable_share_overall: number;
    sparse_quota: Record<string, { needed: number; have: number; met: boolean }>;
    curation?: Record<string, number>;
  } | null;
  pool: { pairs: number; runs: Record<string, string>; depth: number } | null;
  judge_pilot: {
    overall: { n: number; weighted_kappa_linear: number | null; raw_agreement: number };
    by_language?: Record<string, { n: number; weighted_kappa_linear: number | null; raw_agreement: number }>;
  } | null;
  baselines: {
    settings: { primary: string };
    queries_scored: number;
    queries_without_relevant_judgement: string[];
    systems: Record<string, { measures: Record<string, { mean: number; ci95: [number, number] }>; unjudged_in_top10?: number }>;
    groups?: Record<string, Record<string, { queries: number; systems: Record<string, number> }>>;
  } | null;
  coverage_audit: {
    progress: Record<string, number>;
    strata: Record<string, { measures: Record<string, Share> }>;
  } | null;
  coverage_recheck: { agree: number; compared: number; share: number; ci95: [number, number] } | null;
  translation_adequacy: { by_language: Record<string, { adequate: number; of: number; share: number | null; ci95: [number, number] | null }> } | null;
}

export interface CorpusStats {
  source_file: string;
  built: string;
  commit: string;
  snapshot: Record<string, unknown>;
  by_source: Record<string, number>;
  by_language: Record<string, number>;
  by_doc_type: Record<string, number>;
  duplicates_merged: number;
}

export interface LedgerRow {
  file: string;
  bytes: number;
  built?: string;
  commit?: string;
  readable?: boolean;
}

/** A part of the system that is missing or not built: the interface shows the reason and the fix. */
export class Unavailable extends Error {
  constructor(
    public part: string,
    public reason: string,
    public fix: string,
  ) {
    super(`${part}: ${reason}`);
  }
}

/** The server refused the input (400, 404, 422): shown to the reader as is. */
export class Refused extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

// In development the server runs on its own port; the release serves the site and the API from one origin.
export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");

function detailText(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d) => (d as { msg?: string }).msg ?? String(d)).join("; ");
  return JSON.stringify(detail);
}

export async function get<T>(path: string, params?: Record<string, string | number | undefined>): Promise<T> {
  const url = new URL(API_BASE + path, typeof window === "undefined" ? "http://localhost" : window.location.href);
  for (const [k, v] of Object.entries(params ?? {})) if (v !== undefined && v !== "") url.searchParams.set(k, String(v));
  let res: Response;
  try {
    res = await fetch(url.toString());
  } catch {
    throw new Unavailable(
      "server",
      "the interface server is not answering",
      "start it from the repository root: uv run python -m server",
    );
  }
  if (res.ok) return (await res.json()) as T;
  const body = await res.json().catch(() => ({ detail: res.statusText }));
  if (res.status === 503 && body.detail && typeof body.detail === "object" && "part" in body.detail) {
    const d = body.detail as { part: string; reason: string; fix?: string };
    throw new Unavailable(d.part, d.reason, d.fix ?? "");
  }
  throw new Refused(res.status, detailText(body.detail));
}

export const enc = (id: string) => encodeURIComponent(id);

export const api = {
  health: () => get<Health>("/api/health"),
  corpusStats: () => get<CorpusStats>("/api/corpus/stats"),
  ledger: () => get<LedgerRow[]>("/api/ledger"),
  results: () => get<InterimReport>("/api/results"),
  findings: () => get<Findings>("/api/findings"),
  overview: (minSize = 10) => get<Overview>("/api/graph/overview", { min_size: minSize }),
  ego: (id: string, budget?: number, relations?: string, depth?: 1 | 2) =>
    get<EgoView>(`/api/graph/ego/${enc(id)}`, { budget, relations, depth }),
  node: (id: string) => get<NodeCard>(`/api/graph/node/${enc(id)}`),
  path: (source: string, target: string) => get<PathView>("/api/graph/path", { source, target }),
  rank: (seeds: string, hubPower: number, restart: number, k = 10) =>
    get<GraphRank>("/api/graph/rank", { seeds, hub_power: hubPower, restart, k }),
  suggest: (q: string) => get<(NodeCard & { closeness: number })[]>("/api/suggest", { q }),
  rings: (lat: number, lon: number, k = 2) => get<Rings>("/api/atlas/rings", { lat, lon, k }),
  documentRings: (id: string, k = 2) => get<Rings>(`/api/graph/rings/${enc(id)}`, { k }),
  find: (q: string) => get<NodeCard[]>("/api/graph/find", { q }),
  places: () => get<Place[]>("/api/atlas/places"),
  near: (lat: number, lon: number, k = 25) => get<NearView>("/api/atlas/near", { lat, lon, k }),
  analyse: (q: string, lang?: string) => get<{ query: string; language: string; tokens: string[] }>("/api/analyse", { q, lang }),
  search: (q: string, system: string, lang?: string, k = 10) => get<SearchView>("/api/search", { q, system, lang, k }),
  explain: (q: string, doc: string, system: string, lang?: string) =>
    get<Explanation>("/api/explain", { q, doc, system, lang }),
  document: (id: string) => get<DocumentView>(`/api/documents/${enc(id)}`),
};

export function label(labels: Labels, fallback: string): string {
  return labels.en ?? labels.hi ?? labels.kn ?? fallback;
}

/** How a fact reads when walked from `from` to the next node: forward ("founded by →") or backward ("← founded by"). */
export function stepLabel(edge: GraphEdge, from: string): string {
  return edge.source === from ? `${edge.relation_label} →` : `← ${edge.relation_label}`;
}

/** A link that downloads a record as a file, with its attribution written in. */
export function downloadUrl(id: string, format: "txt" | "json"): string {
  return `${API_BASE}/api/documents/${enc(id)}/download?format=${format}`;
}
