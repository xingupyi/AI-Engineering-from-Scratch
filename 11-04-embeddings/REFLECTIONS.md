# 11-04 · Embeddings and Vector Representation

## What I learnt

### Embedding
Embedding is a dense vector representing the meaning of a text.

**Older models**
- Each word is its own vector 
- To get a sentence vector, the word vectors have to be combined through averaging: Word order is lost (dog bites man = man bites dog)

**Modern models**
1. (happens internally) Tokenise: Tokeniser splits text into subword pieces and maps each one to an ID with special tokens added (end-of-text)
Eg: "unbelievable" → un + believ + able → [348, 9172, 540]

2. Look up token vectors + add position: 
- Each ID picks one row from an embedding table
- Position information is added so the model knows the word order

3. Pretrain transformer: for model to understand language with context (has not learnt similarity yet)
- *BERT*: predict masked words (eg: I deposited cash at the [mask])
- *LLM based*: predicts the next token

4. Merge token vectors into one vector: 
- *mean pooling*: BERT models
- *last token pooling*: LLM models 

5. Contrastive: train model to push similar pairs together and dissimilar pairs apart

5a. large scale weak pairs: learns similarity 
- Train on hundreds of millions of naturally occurring pairs: question ↔ answer (forums), title ↔ body (articles), query ↔ clicked page


5b.high quality pairs + hard negatives + instructions: model learns which kind of similarity to use for each task
- *high quality pairs*: cleaner labelled data
- *hard negatives*: texts that look similar but mean something different 
- *instructions*: each training query gets a task description

#### (at contrastive step) Similarity metrics: Measures similarity between two embedding vectors

1. **Cosine similarity**: 
- Ignores magnitude and fines the angle between two vectors
- use case: Default for most use cases unless length sensitive

2. **Dot product**: 
- identical to cosine similarity except it considers magnitude of vectors
    - hence identical to cosine similarity for normalised vector embeddings
- fast to compute
- use case: useful for cases like recommendation vectors where magnitude matters

3. **Euclidean distance**: 
- straight line distance in vector space --> smaller = more similar
- sensitive to magnitude differences
- use case: use when absolute position in space matters not just direction (clustering)

6. Evaluate: 
- Benchmark on MTEB 

### Using the model
1. Add the prefix or instruction the model expects (queries and documents may need different ones)

2. Tokenize → IDs

3. Run the transformer → one vector per token, hᵢ

4. Pool → one vector, s

5. L₂-normalize → ‖s‖ = 1

6. Store in your VectorIndex / compare with cosine or dot product
- Chunk your documents

#### Chunking Strategy
For documents that are too long to embed as a single vector. (eg: a document covering multiple topics)

![Chunking Strategies](image-1.png)

- **Recursive chunking**: split by larges boundary first (eg: section headers) --> split by paragraph if still too large --> try sentence boundaries

-**Sementic chunking**: embed each sentence --> group consecutive sentences with similar embeddings --> embedding similarity drops below a threshold --> start a new chunk

**sweet spot for most systems: 256-512 token chunks with 50-token overlap**

- Embed each chunk → one vector per chunk

- Insert into the vector DB: vector + ID + metadata (source file, page, original text)

- DB builds its search index (e.g. an HNSW graph) so searches are fast later

7.Query the model

#### How the vectors DB is searched
1. Embed query with same model and correct query prefix 

2. Send query vector to DB

3. DB finds the top K closest vectors using *similarity metrics*

##### Similarity Search Strategy
- brute-force similarity search compares the query against every stored vector --> with many vectors, this method is too slow

**HNSW**
Smaller accuracy lost for much faster search speed (O(logn) vs O(n))

![HNSW](image.png)

- Creates a layered node graph with top, middle, bottom layer
- The best node in each layer is used as the starting node from the next layer
- Top to middle to bottom becomes more fine nodes

### Bi encoding and cross encoding
![How bi-encoding and cross encoding works together](image-2.png)

**Indexing phase (ahead of time)**
1. Chunk documents
2. Bi-encoder embeds each chunk → vectors
3. Store in the vector DB

**Query phase (every search)**
1. Bi-encoder embeds the query → one vector
2. Vector DB finds the top 100 closest chunks (fast, approximate)
3. Cross-encoder scores each of the 100 (query + chunk) pairs → reorders them
4. Keep the top 10 → show the user or pass to an LLM (RAG)



## What I built
This is a sementic search engine built from scratch without using vector db and external embedding API.

- **Chunk text** by fixed word size (with overlap) or by sentence
- **Embedding** with TF-IDF and L₂ normalisation
    - TF-IDF weights each word by how often it appears in a chunk × how rare it is across all chunks; one dimension per vocabulary word
    - It does not capture meaning or relationships between words: synonyms get separate dimensions, so texts with no shared words score 0
    - Replaced in embedding-hf.py with a real embedder (BGE via sentence-transformers). Pairs that scored 0 with TF-IDF now get a positive score, because the model was trained contrastively
- **Similarity functions**: cosine, dot product, Euclidean
    - Because vectors are L₂-normalised, all three give the same ranking
- **Vector index**: stores vectors + text + metadata and does brute-force top-k search (compares the query with every stored vector using the chosen metric); a tiny vector DB without HNSW
- **Semantic search engine** links it all together:
    - Indexing: chunk → fit embedder on all chunks → embed each chunk → store in index
    - Querying: embed query with the same embedder → search index → return top-k chunks with source and score
- **Experiments**: metric comparison, Matryoshka truncation