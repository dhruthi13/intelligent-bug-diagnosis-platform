# RAG Architecture

## What is retrieval-augmented generation?

Retrieval-Augmented Generation (RAG) is a pattern that combines information retrieval with generation. Instead of asking a language model to answer from memory alone, the system retrieves the most relevant historical documents and provides them as context before generating a response.

This is especially useful for bug diagnosis because the system can reference prior bug reports and fixes when reasoning about a new defect.

## Document ingestion

The intake pipeline begins with historical bug reports from various sources such as public bug trackers or testing datasets. These documents are loaded into a structured ingestion pipeline that normalizes them before indexing.

## Data cleaning

Before indexing, records are cleaned to handle:

- missing values
- inconsistent field names
- duplicates
- empty descriptions
- unstructured comments or logs
- mixed-case text and extra whitespace

This keeps the retrieval system reliable and reduces noise.

## Chunking

Large records are split into manageable chunks so a retrieval system can match relevant sections with better accuracy. Each chunk maintains metadata such as bug ID, summary, product, severity, and resolution.

Typical chunk sources include:

- description
- comments
- stack traces
- logs
- resolution text

## Embedding generation

Each chunk is converted into an embedding vector using a sentence transformer model. Embeddings capture semantic meaning rather than only exact text matches.

## Vector database indexing

The generated vectors are stored in a vector database such as ChromaDB. Each document record includes both the text and metadata. This allows fast similarity-based retrieval based on semantic closeness.

## Similarity retrieval

When a new bug report arrives, the system creates an embedding for its text and queries the vector database. It retrieves the nearest historical records using cosine similarity or a related vector similarity metric.

## Context construction

The retrieved bug records are assembled into a context block. This context contains:

- bug ID
- summary
- description
- severity
- resolution
- similarity score

This retrieved context is then available for reasoning or future LLM-based diagnosis steps.

## LLM-based response generation

In a later milestone, a language model can take the retrieved context and the new bug report, then suggest:

- likely root cause categories
- related historical bugs
- relevant remediation steps
- whether the issue may be a duplicate

## Advantages of RAG for bug diagnosis

RAG adds value because it:

- finds similar historical defects even when wording differs
- reduces dependence on random model memory
- makes diagnosis more explainable by grounding answers in evidence
- supports future multi-agent workflows and reasoning chains

## Scope in this milestone

This project implements the retrieval foundation without pretending the retrieval stage is a full autonomous diagnosis engine. The architecture is modular and ready for future LLM integration.
