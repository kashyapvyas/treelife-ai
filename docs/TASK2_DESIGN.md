# Task 2 Design Notes

## What the task is solving

Task 2 is not about increasing Claude/OpenAI's context window. It is about avoiding waste of that context window.

The working design separates:

- **persistent knowledge** - stored outside the chat
- **retrieval** - select only evidence relevant to the current question
- **reasoning** - performed by Claude/ChatGPT using that evidence
- **binary mutation** - performed deterministically, not by the LLM

## Roadblock 1 - repeated uploads

Every file is SHA256 hashed. If the same content is uploaded again into the same workspace, ingestion returns `deduplicated=true` and reuses the previous index.

## Roadblock 2 - information overload

Documents are extracted into source-aware sections and chunks. Search returns only a small top-k evidence set rather than the entire workspace.

The demo uses SQLite FTS5 when available and a deterministic lexical fallback. This avoids paying for an embedding API just to prove the architecture. A production version can switch the search tool behind the same n8n contract to hybrid BM25 + vector search + reranking.

## Roadblock 3 - the re-read tax

The indexed workspace is independent of any Claude/ChatGPT conversation. A new native chat can use the same workspace ID and n8n MCP connector.

The optional durable-memory tools store concise verified conclusions such as:

`Master Agreement payment term is Net 45; source: Master_Agreement.pdf, Commercial Terms.`

This is not a dump of hidden chain-of-thought. It is explicit workspace state/facts worth retaining across conversations.

## Roadblock 4 - file corruption

The model never emits XLSX/DOCX binary bytes.

For XLSX the patch specifies sheet/cell/expected/new. The service:

1. copies the source
2. checks the existing cell against `expected`
3. applies the single change
4. saves a versioned copy
5. reopens it for structural validation

For DOCX, exact text replacement follows the same copy -> patch -> reparse process.

Macro-enabled workbooks are deliberately refused in the demo rather than risking macro corruption.

## Token-efficiency metric

The UI shows an estimated comparison:

- full workspace characters / 4
- retrieved evidence characters / 4
- percentage of context not sent

This is a demo estimate only; actual model tokenization varies.

## Quality strategy

Cheap retrieval should not become blind retrieval. The native model can:

- list files first when it needs a workspace overview
- run multiple focused search calls for a cross-audit
- constrain a search to one exact filename for deep work
- search durable prior findings when a new conversation depends on older conclusions
- retrieve supporting evidence before calling the edit tool

For production, add semantic embeddings, hybrid retrieval and a reranker, but keep the same n8n MCP interface.
