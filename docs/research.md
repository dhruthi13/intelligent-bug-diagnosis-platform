# Research and literature

A defect report connects user impact, a reproducible trigger, environment, expected and observed behavior, and sometimes an exception trace. A historical record also needs an original ID, product/component, timestamps, workflow status and provenance. A closed report can lack a verified fix. Treat a status, a diagnosis and a patch as three different kinds of evidence.

## Workflow and alternatives

Conventional debugging starts with reproduction, severity triage and the earliest observable failure. Text search and stack signatures work well with exact identifiers but miss paraphrases. Manual review determines whether a similar stack actually reflects the same defect. A generative model can propose code quickly but can miss requirements and may return a plausible answer unrelated to the input. The optional Council therefore reports confidence separately from successful example checks.

[Sentence-BERT, Reimers and Gurevych, 2019](https://aclanthology.org/D19-1410/) describes independently encoded sentences for scalable similarity search. The application uses the [all-MiniLM-L6-v2 model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) to map chunks into 384-dimensional vectors. Cosine proximity measures semantic alignment and cannot establish a shared cause. Approximate nearest-neighbor search trades exhaustive scoring for response time.

[Lewis et al., 2020](https://arxiv.org/abs/2005.11401) combine retrieval and generation. Here the main pipeline uses retrieval-augmented **rules**. The five agents do not train a neural generator or call a language model on every report. Separating agents makes log extraction independently measurable, preserves evidence provenance, allows partial diagnosis after a parser failure and permits a different duplicate threshold from the stricter recommendation checks. The trade-off is more interfaces and propagation of imperfect upstream decisions.

## Public issue sources

Mozilla's [Bugzilla](https://bugzilla.mozilla.org/) uses numeric IDs, components and comments. The local Bugzilla examples include enhancement requests. [Mozilla PDF.js](https://github.com/mozilla/pdf.js/issues), [Apache Arrow](https://github.com/apache/arrow/issues) and [Eclipse JDT Core](https://github.com/eclipse-jdt/eclipse.jdt.core/issues) use repository-scoped numbers, bodies and labels. The [issues endpoint](https://docs.github.com/en/rest/issues/issues) can also return pull requests. The collector removes those and records a source link. Source selection favors available closed reports and underrepresents active, confidential and poorly labeled issues. The [manifest](DATASET_MANIFEST.md) separates sources from synthetic examples and approved local knowledge.

## Selection

React supports structured cards and file input without a new design system. FastAPI and Pydantic separate payload validation from rule execution. SQLite is convenient for local transactional storage. Chroma provides persistent cosine search with metadata and field-level traceability. Local embeddings reduce network dependence after the initial download. Costs include CPU latency, one-machine persistence, difficulty coordinating updates across two stores and limited interpretation of unseen programming errors. See [technology notes](technology_selection.md) and the [measured error analysis](m4_test_results.md).
