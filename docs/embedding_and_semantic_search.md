# Embeddings and Semantic Search

## What are text embeddings?

Text embeddings are numerical vector representations of text. They capture semantic meaning, not just literal word matches. Similar ideas produce nearby vectors in latent space.

For example, phrases such as "database timeout after retry" and "request fails after repeated retries" may be semantically related even if they do not share the same exact words.

## How Sentence Transformers work

Sentence Transformers are embedding models that turn text into dense vectors optimized for semantic similarity. The `all-MiniLM-L6-v2` model is a lightweight sentence-transformer model that is suitable for local experimentation without a paid API.

These models are trained on sentence-level similarity tasks, which makes them useful for tasks such as:

- semantic search
- duplicate detection
- document clustering
- nearest-neighbor retrieval

## Cosine similarity

Cosine similarity measures the angle between two vectors. In semantic search, the system compares the embedding of a new bug description against the embeddings of historical bug records.

- High cosine similarity indicates similar meaning
- Low similarity suggests different context or unrelated issues

## Vector search

A vector database stores item embeddings and retrieves records using nearest-neighbor search. This is more flexible than traditional keyword matching because it handles paraphrasing and conceptual similarity.

## Semantic similarity vs keyword matching

Keyword matching looks for shared terms or exact substrings. Semantic matching looks at meaning.

Keyword matching is useful for literal searches, but it fails when:

- wording changes
- synonyms are used
- descriptions are longer and less uniform
- the same defect is described differently by different contributors

Semantic search helps because similar bugs can be found even if they describe the same problem with different wording.

## How similar historical bug reports are retrieved

The retrieval flow is:

1. clean and normalize the new bug report
2. convert it into an embedding
3. compare it to stored historical embeddings
4. find the nearest neighbors in vector space
5. return the most relevant historical issues with metadata and similarity score

This provides a practical foundation for duplicate detection and root-cause surfacing.
