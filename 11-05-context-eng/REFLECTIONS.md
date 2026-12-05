# 11-05 · Context Engineering

## What I learnt
Maximising signal-to-noise ratio within the context window

### Distribution of Tokens

### Context Window Position
![Lost in Haystack](image-1.png)

### Context Compression Strategy
1. History summarisation
2. Relevance filtering: score each retrieved document chunk against query and drop documents below threshold
3. Tool Pruning: only select tools relevant to query
4. Recursive summarisation for long docs: summarise each section --> summarise the summaries

### 3 Levels of Memory Systems
![Memory Systems](image.png)

### Dynamic Context Assembly
1. Classify the query intent
2. Select relevant tools (not all tools)
3. Retrieve relevant documents (not a fixed set)
4. Include relevant history turns (not all history)
5. Add few-shot examples that match the task type
6. Order everything by importance: critical first, important last, optional in the middle


## What I built
1. Context Budget Manager: tracks how many tokens each component uses and enforces limits

2. Ordering documents by relevance: most relevant items go first and last
- Relevance calculated by the overlap in query words and document words

3. Conversation History Compressor: summarise old conversations to reclaim token budget
- if current total tokens > max history tokens AND > 2 convos exist --> Compress oldest two turns into summary of 100 words (not semantic based)

**Context-eng-claude.py: Harness Managed Context**
- Similar to Claude Code, this project does not use the entire document and tool kit base as context when given a query

- Tried actual claude API to write document summary instead of dummy context summariser
- Things that stay the same: when history becomes too long, old turns are still removed and recent turns are kept in full
- Difference: old turns sent to llm to ask what is worth keeping

4. Dynamic Tool Selector: only include tools most relevant to query
- Built a list of tools each with *category* labels
- Create a dictionary of relevant/correlating query key words with the category labels (eg: code: code, function, bug etc)
- Calculate relevance score based on query kw and tool category kw overlap
- Only select tools with score > 0.5 * max relevance score

5. Full context pipline (all relevance is wrt query): set token budget -> allocate maximum token budget for each component -> score relevance of documents -> discard irrelevant document -> reorder document in order of relevance -> compress history conversation -> return budget
