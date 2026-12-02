# 11-03 · Structured Outputs

## What I learnt this lesson
There is inconsistency JSON output when using a prompt based approach.

Potential fixes:
1. **Prompt based approach**: Even with a retry loop, the LLM might produce different sets of data. This is because the model generates tokens left to right. At each position, the model picks the next most likely vocabulary where most of the options produces invalid JSON.

2.**JSON mode when calling API**: The API can only ensure a JSON is returned, the schema might not be as expected.

3.**Schema mode**: API takes a given JSON schema to ensure that a JSON following the schema is produced.

4.**Constrained decoding**:  At each token position during generation, a decoder masks out all tokens that would produce an invalid JSON output

Even with schema enforcement, structured output may fail:
1. Hallucinated values
2. Enum confusion: the model outputs something that is not part of the constrained failed (although it might make sense)
## What I built
Conventionally, when using Anthropic's API (for eg), Pydantic is used with Anthropic's tool calling: Pydantic model → (generates) schema → (sent as) tool input_schema → model fills it in (instead of generating free text) → dict comes back → Pydantic validates it → typed Product object

This project replicates the entire workflow from scratch.
1. Pydantic model: SchemaField + the fields dict
2. Generates Schema: python_type_to_schema() (one field) + model_to_schema()
3. sent as tool input_schema: product_schema passed into simulate_llm_extraction()
4. model fills it in: simulate_llm_extraction()
5. dict comes back: json.loads(raw) inside extract_with_retry()
6. Pydantic validates it: validate_schema() → _validate()


