async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = await response.json();
      detail = payload.detail ?? detail;
    } catch {
      detail = await response.text();
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const api = {
  health: () => request<import("./types").Health>("/api/health"),
  collections: () => request<import("./types").Collection[]>("/api/collections"),
  createCollection: (name: string, description: string) =>
    request<import("./types").Collection>("/api/collections", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, description }),
    }),
  collection: (id: number) =>
    request<import("./types").Collection & { documents: import("./types").ResearchDocument[] }>(
      `/api/collections/${id}`,
    ),
  upload: async (collectionId: number, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<import("./types").ResearchDocument>(`/api/collections/${collectionId}/documents`, {
      method: "POST",
      body,
    });
  },
  documentText: (id: number) => request<import("./types").DocumentText>(`/api/documents/${id}/text`),
  search: (query: string, collectionId: number | null, mode: string) =>
    request<{ query: string; mode: string; hits: import("./types").SearchHit[] }>("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, collection_id: collectionId, mode, limit: 10 }),
    }),
  extractClaims: (collectionId: number) =>
    request<import("./types").Claim[]>(`/api/collections/${collectionId}/claims/extract`, {
      method: "POST",
    }),
  claims: (collectionId: number) =>
    request<import("./types").Claim[]>(`/api/collections/${collectionId}/claims`),
  checkClaim: (collectionId: number, text: string) =>
    request<import("./types").Claim>("/api/claims/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ collection_id: collectionId, text }),
    }),
  conflicts: (collectionId: number) =>
    request<import("./types").Conflict[]>(`/api/collections/${collectionId}/conflicts`),
  findConflicts: (collectionId: number) =>
    request<import("./types").Conflict[]>(`/api/collections/${collectionId}/conflicts/find`, {
      method: "POST",
    }),
  summarize: (collectionId: number, query: string, mode: string) =>
    request<import("./types").Summary>("/api/summaries", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ collection_id: collectionId, query, mode }),
    }),
  sources: (collectionId: number) =>
    request<import("./types").SourceRef[]>(`/api/collections/${collectionId}/sources`),
  createSource: (payload: Omit<import("./types").SourceRef, "id">) =>
    request<import("./types").SourceRef>("/api/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  evaluate: () =>
    request<{
      passed: number;
      total: number;
      ok: boolean;
      note: string;
      results: { id: string; kind: string; passed: boolean; detail: string }[];
    }>("/api/evaluation/run", { method: "POST" }),
};
