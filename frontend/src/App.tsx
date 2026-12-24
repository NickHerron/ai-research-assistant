import { useEffect, useMemo, useState, type FormEvent } from "react";
import { api } from "./api";
import type {
  Claim,
  Collection,
  Conflict,
  DocumentText,
  Evidence,
  Health,
  ResearchDocument,
  SearchHit,
  SourceRef,
  Summary,
  SummaryItem,
} from "./types";

type View = "desk" | "inspect" | "search" | "claims" | "conflicts" | "summary" | "sources" | "evaluation";

function LabelBadge({ label }: { label: Claim["label"] }) {
  return <span className={`label label-${label.replace(" ", "-")}`}>{label}</span>;
}

function visibleClaims(rows: Claim[]): Claim[] {
  const visible = rows.filter((claim) => claim.origin === "extracted" || claim.origin === "user-check");
  const seen = new Set<string>();
  return visible.filter((claim) => {
    const key = `${claim.document_id ?? "none"}:${claim.text}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [activeId, setActiveId] = useState<number | null>(null);
  const [documents, setDocuments] = useState<ResearchDocument[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentText | null>(null);
  const [view, setView] = useState<View>("desk");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [query, setQuery] = useState("90th percentile lead concentration");
  const [mode, setMode] = useState("hybrid");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [claims, setClaims] = useState<Claim[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [sources, setSources] = useState<SourceRef[]>([]);
  const [claimDraft, setClaimDraft] = useState(
    "Lake Meridian water is certified organic and approved for unrestricted swimming.",
  );
  const [evaluation, setEvaluation] = useState<{
    passed: number;
    total: number;
    ok: boolean;
    note: string;
    results: { id: string; kind: string; passed: boolean; detail: string }[];
  } | null>(null);
  const [drawer, setDrawer] = useState<{
    title: string;
    label: Claim["label"];
    evidence: Evidence[];
  } | null>(null);

  const active = useMemo(
    () => collections.find((item) => item.id === activeId) ?? null,
    [collections, activeId],
  );

  async function refreshCollections(preferredId?: number) {
    const rows = await api.collections();
    setCollections(rows);
    const nextId = preferredId ?? activeId ?? rows[0]?.id ?? null;
    setActiveId(nextId);
    if (nextId) {
      const detail = await api.collection(nextId);
      setDocuments(detail.documents);
    } else {
      setDocuments([]);
    }
  }

  useEffect(() => {
    api.health().then(setHealth).catch((err: Error) => setError(err.message));
    refreshCollections().catch((err: Error) => setError(err.message));
    // Initial load only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onCreate(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api.createCollection(name.trim(), description.trim());
      setName("");
      setDescription("");
      await refreshCollections(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create collection.");
    } finally {
      setBusy(false);
    }
  }

  async function onSelectCollection(id: number) {
    setActiveId(id);
    setSelectedDoc(null);
    setDrawer(null);
    setView("desk");
    const detail = await api.collection(id);
    setDocuments(detail.documents);
  }

  async function onUpload(file: File | undefined) {
    if (!file || !activeId) return;
    setBusy(true);
    setError(null);
    try {
      const document = await api.upload(activeId, file);
      await refreshCollections(activeId);
      const text = await api.documentText(document.id);
      setSelectedDoc(text);
      setView("inspect");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function openDocument(id: number) {
    setError(null);
    const text = await api.documentText(id);
    setSelectedDoc(text);
    setView("inspect");
  }

  async function loadClaims(extract = false) {
    if (!activeId) return;
    setBusy(true);
    setError(null);
    try {
      const rows = extract ? await api.extractClaims(activeId) : await api.claims(activeId);
      setClaims(visibleClaims(rows));
      setView("claims");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load claims.");
    } finally {
      setBusy(false);
    }
  }

  async function onCheckClaim(event: FormEvent) {
    event.preventDefault();
    if (!activeId || !claimDraft.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const checked = await api.checkClaim(activeId, claimDraft.trim());
      setClaims(visibleClaims(await api.claims(activeId)));
      setDrawer({ title: checked.text, label: checked.label, evidence: checked.evidence });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check claim.");
    } finally {
      setBusy(false);
    }
  }

  async function loadConflicts() {
    if (!activeId) return;
    setBusy(true);
    setError(null);
    try {
      setConflicts(await api.findConflicts(activeId));
      setView("conflicts");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not find conflicts.");
    } finally {
      setBusy(false);
    }
  }

  async function onSearch(event: FormEvent) {
    event.preventDefault();
    if (!query.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.search(query.trim(), activeId, mode);
      setHits(result.hits);
      setView("search");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed.");
    } finally {
      setBusy(false);
    }
  }

  async function onSummarize(event: FormEvent) {
    event.preventDefault();
    if (!activeId || !query.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.summarize(activeId, query.trim(), "extractive");
      setSummary(result);
      setView("summary");
      if (result.items[0]) {
        setDrawer({
          title: result.items[0].text,
          label: result.items[0].label,
          evidence: result.items[0].evidence,
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build summary.");
    } finally {
      setBusy(false);
    }
  }

  async function loadSources() {
    if (!activeId) return;
    setSources(await api.sources(activeId));
    setView("sources");
  }

  async function runEvaluation() {
    setBusy(true);
    setError(null);
    try {
      const report = await api.evaluate();
      setEvaluation(report);
      await refreshCollections();
      setView("evaluation");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation failed.");
    } finally {
      setBusy(false);
    }
  }

  function openEvidence(item: SummaryItem | Claim) {
    setDrawer({ title: item.text, label: item.label, evidence: item.evidence });
  }

  return (
    <div className={drawer ? "shell with-drawer" : "shell"}>
      <aside className="rail">
        <div className="brand">
          <p className="eyebrow">Local research desk</p>
          <h1>Lake Desk</h1>
          <p className="lede">
            Import sources, inspect extracted text, and keep every later conclusion tied to a passage.
          </p>
        </div>
        <form className="stack" onSubmit={onCreate}>
          <label>
            New collection
            <input value={name} onChange={(event) => setName(event.target.value)} placeholder="Water study" />
          </label>
          <label>
            Description
            <textarea
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              rows={3}
              placeholder="What this collection is for"
            />
          </label>
          <button type="submit" disabled={busy}>
            Create collection
          </button>
        </form>
        <nav className="collection-list" aria-label="Collections">
          {collections.length === 0 ? (
            <p className="empty">No collections yet. Create one to begin.</p>
          ) : (
            collections.map((collection) => (
              <button
                key={collection.id}
                className={collection.id === activeId ? "collection active" : "collection"}
                onClick={() => onSelectCollection(collection.id)}
              >
                <strong>{collection.name}</strong>
                <span>
                  {collection.document_count ?? 0} documents · {collection.char_count ?? 0} characters
                </span>
              </button>
            ))
          )}
        </nav>
        <p className="status">
          {health
            ? "Runs locally. No paid language-model key is required."
            : "Checking local API…"}
        </p>
      </aside>

      <main className="workspace">
        {error ? <div className="banner error">{error}</div> : null}
        {!active ? (
          <section className="empty-state">
            <h2>Start a research collection</h2>
            <p>Collections hold uploaded documents, extracted text, and later evidence tables.</p>
          </section>
        ) : (
          <>
            <header className="workspace-head">
              <div>
                <p className="eyebrow">Collection</p>
                <h2>{active.name}</h2>
                <p>{active.description || "No description yet."}</p>
              </div>
              <label className="upload">
                Upload document
                <input
                  type="file"
                  accept=".pdf,.txt,.md,.markdown,.docx,.html,.htm"
                  onChange={(event) => onUpload(event.target.files?.[0])}
                />
              </label>
            </header>

            <div className="tabs">
              <button className={view === "desk" ? "active" : ""} onClick={() => setView("desk")}>
                Documents
              </button>
              <button
                className={view === "inspect" ? "active" : ""}
                onClick={() => setView("inspect")}
                disabled={!selectedDoc}
              >
                Text inspection
              </button>
              <button className={view === "search" ? "active" : ""} onClick={() => setView("search")}>
                Search
              </button>
              <button className={view === "claims" ? "active" : ""} onClick={() => loadClaims(false)}>
                Claims
              </button>
              <button className={view === "conflicts" ? "active" : ""} onClick={() => loadConflicts()}>
                Conflicts
              </button>
              <button className={view === "summary" ? "active" : ""} onClick={() => setView("summary")}>
                Summary
              </button>
              <button className={view === "sources" ? "active" : ""} onClick={() => loadSources()}>
                Sources
              </button>
              <button className={view === "evaluation" ? "active" : ""} onClick={() => runEvaluation()}>
                Evaluation
              </button>
            </div>

            {view === "desk" ? (
              <section className="doc-grid">
                {documents.length === 0 ? (
                  <p className="empty">Upload a PDF, Markdown, text, DOCX, or HTML file.</p>
                ) : (
                  documents.map((document) => (
                    <article key={document.id} className="doc-card">
                      <p className="eyebrow">{document.filename}</p>
                      <h3>{document.title}</h3>
                      <p>
                        {document.page_count} pages · {document.char_count} characters
                      </p>
                      {document.parse_status === "no_text_layer" ? (
                        <p className="warn">{document.parse_warning}</p>
                      ) : (
                        <p className="ok">Text layer extracted</p>
                      )}
                      <button onClick={() => openDocument(document.id)}>Inspect text</button>
                    </article>
                  ))
                )}
              </section>
            ) : null}

            {view === "inspect" && selectedDoc ? (
              <section className="inspector">
                <div className="inspector-meta">
                  <h3>{selectedDoc.document.title}</h3>
                  <p>
                    {selectedDoc.document.filename} · {selectedDoc.document.parse_status}
                  </p>
                  {selectedDoc.document.parse_warning ? (
                    <p className="warn">{selectedDoc.document.parse_warning}</p>
                  ) : null}
                </div>
                {selectedDoc.pages.map((page) => (
                  <article key={page.page_number} className="page">
                    <header>
                      Page {page.page_number} · characters {page.char_start}–{page.char_end}
                    </header>
                    <pre>{page.text || "No text extracted from this page."}</pre>
                  </article>
                ))}
              </section>
            ) : null}

            {view === "claims" ? (
              <section>
                <div className="toolbar">
                  <button onClick={() => loadClaims(true)} disabled={busy}>
                    Extract claims from sources
                  </button>
                  <p>
                    Labels distinguish source-supported passages from unsupported statements. Matched
                    text is not treated as verified information.
                  </p>
                </div>
                <form className="search-form" onSubmit={onCheckClaim}>
                  <input
                    value={claimDraft}
                    onChange={(event) => setClaimDraft(event.target.value)}
                    placeholder="Check a claim against this collection"
                  />
                  <button type="submit" disabled={busy}>
                    Check claim
                  </button>
                </form>
                {claims.length === 0 ? (
                  <p className="empty">Extract claims to build a source-linked table.</p>
                ) : (
                  <div className="table-scroll">
                  <table className="claim-table">
                    <thead>
                      <tr>
                        <th>Claim</th>
                        <th>Label</th>
                        <th>Source</th>
                        <th>Span</th>
                      </tr>
                    </thead>
                    <tbody>
                      {claims.map((claim) => (
                        <tr key={claim.id}>
                          <td data-label="Claim">
                            <button className="linkish" onClick={() => openEvidence(claim)}>
                              {claim.text}
                            </button>
                          </td>
                          <td data-label="Label">
                            <LabelBadge label={claim.label} />
                          </td>
                          <td data-label="Source">
                            {claim.evidence[0]?.filename ?? "No supporting passage"}
                            <br />
                            page {claim.page_number ?? "—"}
                          </td>
                          <td data-label="Span">
                            {claim.char_start ?? "—"}–{claim.char_end ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </div>
                )}
              </section>
            ) : null}

            {view === "conflicts" ? (
              <section>
                {conflicts.length === 0 ? (
                  <p className="empty">No conflicting figures or dates were found in the extracted claims.</p>
                ) : (
                  conflicts.map((conflict) => (
                    <article key={conflict.id} className="hit">
                      <header>
                        <strong>{conflict.topic}</strong>
                        <span>{conflict.reason}</span>
                      </header>
                      <p>
                        <LabelBadge label={conflict.claim_a.label} /> {conflict.claim_a.text}
                      </p>
                      <p>
                        <LabelBadge label={conflict.claim_b.label} /> {conflict.claim_b.text}
                      </p>
                      <button onClick={() => openEvidence(conflict.claim_a)}>Inspect first passage</button>
                    </article>
                  ))
                )}
              </section>
            ) : null}

            {view === "search" ? (
              <section className="search-panel">
                <form className="search-form" onSubmit={onSearch}>
                  <input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="Search uploaded documents"
                  />
                  <select value={mode} onChange={(event) => setMode(event.target.value)}>
                    <option value="hybrid">Hybrid</option>
                    <option value="lexical">Lexical</option>
                    <option value="embedding">Embedding</option>
                  </select>
                  <button type="submit" disabled={busy}>
                    Search
                  </button>
                </form>
                {hits.length === 0 ? (
                  <p className="empty">Search a collection to retrieve passages with highlighted terms.</p>
                ) : (
                  hits.map((hit) => (
                    <article key={`${hit.chunk_id}-${hit.path}`} className="hit">
                      <header>
                        <strong>{hit.document_title}</strong>
                        <span>
                          {hit.filename} · page {hit.page_number ?? "—"} · {hit.path} · score{" "}
                          {hit.score.toFixed(3)}
                        </span>
                      </header>
                      <p dangerouslySetInnerHTML={{ __html: hit.highlighted }} />
                      <button onClick={() => openDocument(hit.document_id)}>Open source</button>
                    </article>
                  ))
                )}
              </section>
            ) : null}

            {view === "summary" ? (
              <section>
                <form className="search-form" onSubmit={onSummarize}>
                  <input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    placeholder="Summarize retrieved passages"
                  />
                  <button type="submit" disabled={busy}>
                    Build extractive summary
                  </button>
                </form>
                <p className="empty">
                  Default summaries copy retrieved sentences. They do not rewrite unsupported claims
                  into confident prose. Local generation is{" "}
                  {health?.local_generation_enabled ? "enabled" : "disabled"}.
                </p>
                {health?.local_generation_enabled ? (
                  <button
                    disabled={busy}
                    onClick={async () => {
                      if (!activeId) return;
                      setBusy(true);
                      try {
                        const result = await api.summarize(activeId, query.trim(), "local-generation");
                        setSummary(result);
                        if (result.items[0]) {
                          setDrawer({
                            title: result.items[0].text,
                            label: result.items[0].label,
                            evidence: result.items[0].evidence,
                          });
                        }
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Local generation failed.");
                      } finally {
                        setBusy(false);
                      }
                    }}
                  >
                    Optional local generation
                  </button>
                ) : null}
                {summary?.items.map((item) => (
                  <article key={item.position} className="hit">
                    <LabelBadge label={item.label} />
                    <p>{item.text}</p>
                    <button onClick={() => openEvidence(item)}>Inspect evidence</button>
                  </article>
                ))}
              </section>
            ) : null}

            {view === "evaluation" ? (
              <section>
                {evaluation ? (
                  <>
                    <p>
                      {evaluation.passed}/{evaluation.total} checks passed. {evaluation.note}
                    </p>
                    <div className="table-scroll">
                    <table className="claim-table">
                      <thead>
                        <tr>
                          <th>Check</th>
                          <th>Kind</th>
                          <th>Result</th>
                        </tr>
                      </thead>
                      <tbody>
                        {evaluation.results.map((item) => (
                          <tr key={item.id}>
                            <td data-label="Check">{item.id}</td>
                            <td data-label="Kind">{item.kind}</td>
                            <td data-label="Result">{item.passed ? "pass" : `fail: ${item.detail}`}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    </div>
                  </>
                ) : (
                  <p className="empty">Run the fixed-corpus evaluation to check known answers and conflicts.</p>
                )}
              </section>
            ) : null}

            {view === "sources" ? (
              <section>
                {sources.length === 0 ? (
                  <p className="empty">Sources appear after documents are imported.</p>
                ) : (
                  <div className="table-scroll">
                  <table className="claim-table">
                    <thead>
                      <tr>
                        <th>Key</th>
                        <th>Title</th>
                        <th>Year</th>
                        <th>Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {sources.map((source) => (
                        <tr key={source.id}>
                          <td data-label="Key">{source.citation_key}</td>
                          <td data-label="Title">{source.title}</td>
                          <td data-label="Year">{source.year}</td>
                          <td data-label="Notes">{source.notes}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  </div>
                )}
              </section>
            ) : null}
          </>
        )}
      </main>

      {drawer ? (
        <aside className="drawer" aria-label="Evidence drawer">
          <header>
            <p className="eyebrow">Evidence</p>
            <button className="linkish" onClick={() => setDrawer(null)}>
              Close
            </button>
          </header>
          <LabelBadge label={drawer.label} />
          <p className="drawer-claim">{drawer.title}</p>
          {drawer.evidence.length === 0 ? (
            <p className="warn">No supporting passage was found. This conclusion stays unsupported.</p>
          ) : (
            drawer.evidence.map((item, index) => (
              <article key={`${item.document_id}-${index}`} className="page">
                <header>
                  {item.filename ?? item.document_title} · page {item.page_number ?? "—"} · characters{" "}
                  {item.char_start ?? "—"}–{item.char_end ?? "—"}
                </header>
                <pre>{item.passage}</pre>
                <button onClick={() => openDocument(item.document_id)}>Open source document</button>
              </article>
            ))
          )}
        </aside>
      ) : null}
    </div>
  );
}
