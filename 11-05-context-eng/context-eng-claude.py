import os
import importlib.util
from pathlib import Path

# "context-eng" has a hyphen, so it can't be imported with a normal import statement.
_spec = importlib.util.spec_from_file_location("context_eng", Path(__file__).with_name("context-eng.py"))
context_eng = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(context_eng)
ContextEngine = context_eng.ContextEngine
count_tokens = context_eng.count_tokens

MODEL = "claude-haiku-5-5"   # small, fast, cheap: summaries don't need a big model
SUMMARY_MAX_TOKENS = 400     # hard ceiling on the summary's length
KEEP_RECENT = 4              # recent turns always kept word for word

SYSTEM_PROMPT = """You maintain the long-term memory of a conversation between a user and an AI assistant.
You will get the CURRENT SUMMARY (may be empty) and OLD TURNS that are about to be deleted.
Write an UPDATED SUMMARY that merges both.

Keep: facts, numbers, names, file/function names, decisions made, user preferences,
constraints, and questions still open.
Drop: greetings, filler, repeated explanations, anything already resolved and unimportant.

Rules:
- Bullet points, under 200 words total.
- Never invent anything that is not in the input.
- If newer turns contradict the summary, keep the newer information.
- Output only the summary, no preamble."""

def llm_update_summary(client, current_summary: str, old_turns) -> str:
    transcript = "\n".join(f"<{t['role']}>{t['content']}</{t['role']}>" for t in old_turns)
    user_msg = (f"<current_summary>\n{current_summary or '(empty)'}\n</current_summary>\n\n"
                f"<old_turns>\n{transcript}\n</old_turns>")
    resp = client.messages.create(
        model=MODEL,
        max_tokens=SUMMARY_MAX_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_msg}],
    )
    
    return resp.content[0].text.strip()  # return the summary text

def fallback_summary(current_summary: str, old_turns) -> str:
    """The old toy method, used only if the API call fails."""
    parts = [f"{t['role']}: {t['content'][:100]}" for t in old_turns]
    return (current_summary + "\n" if current_summary else "") + " | ".join(parts)

class LLMConversationManager:
    def __init__(self, client, threshold: int = 5_000, keep_recent: int = KEEP_RECENT):
        self.client = client
        self.threshold = threshold
        self.keep_recent = keep_recent
        self.summary = ""      # one rolling summary, counted in the budget
        self.turns = []
        self.llm_calls = 0
        self.fallbacks = 0

    def add_turn(self, role: str, content: str):
        self.turns.append({"role": role, "content": content})
        self._compress_if_needed()

    def token_count(self) -> int:
        return count_tokens(self.summary) + sum(count_tokens(t["content"]) for t in self.turns)

    def _compress_if_needed(self):
        #compression logic stay the same
        if self.token_count() <= self.threshold:
            return
        # Work out how many whole pairs to remove, then summarize them in ONE call
        n_remove = 0
        total = self.token_count()
        while total > self.threshold and len(self.turns) - (n_remove + 2) >= self.keep_recent:
            total -= sum(count_tokens(t["content"]) for t in self.turns[n_remove:n_remove + 2])
            n_remove += 2
        if n_remove == 0:
            return  # only protected recent turns left
        old, self.turns = self.turns[:n_remove], self.turns[n_remove:]
        try:
            self.summary = llm_update_summary(self.client, self.summary, old)
            self.llm_calls += 1
        except Exception as e:  # network error, rate limit, bad key...
            print(f"[summarizer] API failed ({type(e).__name__}), using fallback")
            self.summary = fallback_summary(self.summary, old)
            self.fallbacks += 1

    def get_context(self) -> str:
        head = f"[summary of earlier conversation]\n{self.summary}\n" if self.summary else ""
        return head + "\n".join(f"[{t['role']}] {t['content']}" for t in self.turns)
 
def make_client():
# Load keys from a .env file next to this script (pip install python-dotenv)
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        print("python-dotenv not installed: .env file not loaded")
    if os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic
        print(f"Using real API, model {MODEL}")
        return anthropic.Anthropic()
    print("No ANTHROPIC_API_KEY found: returning 0")
    return 0
       
if __name__ == "__main__":
    client = make_client()
    engine = ContextEngine()  # uses its built-in system_prompt and knowledge_base
    engine.system_prompt = "You are a helpful engineering assistant."
    history_cap = engine.conversation.max_history_tokens  # 5000
    engine.conversation = LLMConversationManager(client, threshold=history_cap)  # the swap

    engine.chat("My Python function throws KeyError: 'user_id' when the API returns no user. "
                "I'm on Python 3.12 and the function is get_profile() in services/users.py.")
    for i in range(10):
        engine.chat(f"Follow-up {i}: here is more log output " + "log line detail " * 200)

    h = engine.conversation
    print(f"\nturns kept: {len(h.turns)}  history tokens: {h.token_count()}  "
          f"LLM calls: {h.llm_calls}  fallbacks: {h.fallbacks}")
    print("\n--- summary ---\n" + h.summary)
    


