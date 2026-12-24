# Limitations

- Scanned PDFs without a text layer cannot be searched or cited. The interface reports the missing text layer. Free local OCR is not included.
- PDF extraction depends on the text layer PyMuPDF can read. Unusual encodings or complex layouts can lose structure.
- DOCX import reads paragraph text. Headers, comments, and tracked changes are not a separate research surface.
- Embeddings need a one-time model download. Without that model, hashing embeddings keep the demo running with weaker semantic search.
- Claim extraction is sentence-based. It will miss claims that span sentences or appear only in tables.
- Support labeling uses text overlap and shared numbers. A paraphrase can be marked unsupported even when a careful reader would see a relationship.
- Conflict detection is topic-and-figure based. It can flag figures that a domain expert would treat as different measurements, such as a system-wide percentile and a single intake sample. Both passages are shown so the difference can be inspected.
- The sample corpus is fictional CC0 demonstration material.
- The application does not authenticate users and is intended for a local demo.
- Optional local generation can invent sentences. Invented sentences remain labeled unsupported or model interpretation. They are not rewritten into confident unsourced prose.
