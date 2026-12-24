import { FormEvent, useEffect, useMemo, useState } from "react";
import { api } from "./api";
import type {
  Claim,
  Collection,
  Conflict,
  DocumentText,
  Health,
  ResearchDocument,
  SearchHit,
} from "./types";

type View = "desk" | "inspect" | "search" | "claims" | "conflicts";

function LabelBadge({ label }: { label: Claim["label"] }) {
  return <span className={`label label-${label.replace(" ", "-")}`}>{label}</span>;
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
  const [claimDraft, setClaimDraft] = useState(
    "Lake Meridian water is certified organic and approved for unrestricted swimming.",
  );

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
      setClaims(rows);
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
      await api.checkClaim(activeId, claimDraft.trim());
      setClaims(await api.claims(activeId));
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

  return (
    <div className="shell">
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
            ) : selectedDoc ? (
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
            ) : view === "claims" ? (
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
                          <td>{claim.text}</td>
                          <td>
                            <LabelBadge label={claim.label} />
                          </td>
                          <td>
                            {claim.evidence[0]?.filename ?? "No supporting passage"}
                            <br />
                            page {claim.page_number ?? "—"}
                          </td>
                          <td>
                            {claim.char_start ?? "—"}–{claim.char_end ?? "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </section>
            ) : view === "conflicts" ? (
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
                    </article>
                  ))
                )}
              </section>
            ) : view === "search" ? (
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
                          {hit.filename} · page {hit.page_number ?? "—"} · {hit.path} · score {hit.score}
                        </span>
                      </header>
                      <p dangerouslySetInnerHTML={{ __html: hit.highlighted }} />
                      <button onClick={() => openDocument(hit.document_id)}>Open source</button>
                    </article>
                  ))
                )}
              </section>
            ) : (
              <p className="empty">Select a document to inspect its extracted text.</p>
            )}
          </>
        )}
      </main>
    </div>
  );
}
