"""
Structured outputs with the Anthropic SDK: two ways to get typed data back.

  A) Tool use:          the "tool call" the model makes IS your data
  B) Structured output: messages.parse() + a Pydantic model (newer, simplest)

Setup (once):
  python -m venv .venv && source .venv/bin/activate      # Windows: .venv\\Scripts\\activate
  pip install anthropic pydantic python-dotenv
  echo "ANTHROPIC_API_KEY=sk-ant-..." > .env             # never commit this file

Run:
  python extract_product.py
"""

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

load_dotenv()                      # reads ANTHROPIC_API_KEY from .env
client = anthropic.Anthropic()     # picks the key up from the environment

# Haiku is the cheap, fast model meant for extraction jobs like this one.
MODEL = "claude-haiku-5-5"


# ---- The contract: one Pydantic model, used by both approaches ----------------
class Product(BaseModel):
    product: str
    price: float
    in_stock: bool


# ---- A) Tool use ---------------------------------------------------------------
EXTRACT_TOOL = {
    "name": "extract_product",
    "description": "Record the product details found in the text.",
    "strict": True,  # input is guaranteed to follow input_schema
    "input_schema": {
        "type": "object",
        "properties": {
            "product": {"type": "string", "description": "Product name"},
            "price": {"type": "number", "description": "Price as a number, no currency symbol"},
            "in_stock": {"type": "boolean", "description": "True if available to buy now"},
        },
        "required": ["product", "price", "in_stock"],
        "additionalProperties": False,
    },
}


def extract_with_tool(text: str) -> Product:
    response = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        tools=[EXTRACT_TOOL],
        tool_choice={"type": "any"},  # must call a tool; we only offer one
        messages=[{"role": "user", "content": f"Extract the product details:\n\n{text}"}],
    )

    # The answer arrives as a tool_use block, not as text.
    tool_block = next(b for b in response.content if b.type == "tool_use")
    print(f"   raw tool input : {tool_block.input}")
    print(f"   tokens in/out  : {response.usage.input_tokens}/{response.usage.output_tokens}")

    # Defense in depth: validate anyway (also gives you a typed object).
    return Product.model_validate(tool_block.input)


# ---- B) Structured outputs with messages.parse() ------------------------------
def extract_with_parse(text: str) -> Product:
    response = client.messages.parse(
        model=MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": f"Extract the product details:\n\n{text}"}],
        output_format=Product,  # SDK turns the model into a JSON Schema for you
    )
    if response.stop_reason == "max_tokens":
        raise RuntimeError("Output was cut off; raise max_tokens")
    return response.parsed_output  # already a validated Product


# ---- Try both on easy and tricky inputs ---------------------------------------
SAMPLES = [
    "Sony WH-1000XM5, $348, in stock",
    "The Kindle Paperwhite is sold out right now; it was going for 149.99 dollars.",
    "Bose QC Ultra headphones. Price: 429 USD. Ships today!",
]

if __name__ == "__main__":
    for text in SAMPLES:
        print(f"\nINPUT: {text}")
        for label, fn in [("A) tool use", extract_with_tool), ("B) parse()", extract_with_parse)]:
            try:
                result = fn(text)
                print(f"{label:<13}-> {result!r}")
            except ValidationError as e:
                print(f"{label:<13}-> validation failed:\n{e}")
            except anthropic.APIError as e:
                print(f"{label:<13}-> API error: {e}")