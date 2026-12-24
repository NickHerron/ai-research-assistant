export type Label = "source-supported" | "model interpretation" | "unsupported";

export type Collection = {
  id: number;
  name: string;
  description: string;
  created_at: string;
  document_count?: number;
  char_count?: number;
};

export type ResearchDocument = {
  id: number;
  collection_id: number;
  filename: string;
  media_type: string;
  title: string;
  page_count: number;
  char_count: number;
  parse_status: string;
  parse_warning: string | null;
  has_text_layer: number;
  created_at: string;
};

export type DocumentText = {
  document: ResearchDocument;
  full_text: string;
  pages: { page_number: number; text: string; char_start: number; char_end: number }[];
  chunks: {
    id: number;
    page_number: number | null;
    chunk_index: number;
    text: string;
    char_start: number;
    char_end: number;
  }[];
};

export type SearchHit = {
  chunk_id: number;
  document_id: number;
  document_title: string;
  filename: string;
  page_number: number | null;
  char_start: number;
  char_end: number;
  text: string;
  highlighted: string;
  score: number;
  path: string;
};

export type Evidence = {
  document_id: number;
  document_title?: string;
  filename?: string;
  chunk_id: number | null;
  passage: string;
  char_start: number | null;
  char_end: number | null;
  page_number: number | null;
  score: number;
  relation: string;
};

export type Claim = {
  id: number;
  collection_id: number;
  document_id: number | null;
  chunk_id: number | null;
  text: string;
  label: Label;
  origin: string;
  char_start: number | null;
  char_end: number | null;
  page_number: number | null;
  evidence: Evidence[];
};

export type Conflict = {
  id: number;
  topic: string;
  reason: string;
  claim_a: Claim;
  claim_b: Claim;
};

export type SummaryItem = {
  position: number;
  text: string;
  label: Label;
  claim_id: number | null;
  evidence: Evidence[];
};

export type Summary = {
  id: number;
  query: string;
  mode: string;
  items: SummaryItem[];
};

export type SourceRef = {
  id: number;
  collection_id: number;
  document_id: number | null;
  citation_key: string;
  authors: string;
  year: string;
  title: string;
  publisher: string;
  notes: string;
};

export type Health = {
  status: string;
  paid_llm_required: boolean;
  local_generation_enabled: boolean;
  embedding_backend: string;
  embedding_ready?: boolean;
  generation_available?: boolean;
};
