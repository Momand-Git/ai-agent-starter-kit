"""Standard OpenAI connection - works in Python, VS Code and Google Colab.

Use in any project:
    from openai_connect import get_client, ask, MODEL
    print(ask("Hello"))
"""
import os

from openai import OpenAI  # pip install openai

MODEL = "gpt-4o-mini"  # cheap and fast; change in one place for the whole project


def get_client() -> OpenAI:
    """Find the key (Windows/VS Code env var first, then Colab Secrets) and return a client."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        try:  # Google Colab: key icon (Secrets) > OPENAI_API_KEY, notebook access ON
            from google.colab import userdata
            key = userdata.get("OPENAI_API_KEY")
        except Exception:
            pass
    if not key:
        raise RuntimeError(
            "OPENAI_API_KEY not found. On Windows run: setx OPENAI_API_KEY \"sk-...\" "
            "then restart VS Code. In Colab add it under Secrets (key icon), turn on "
            "Notebook access, and run the cell again after clicking Grant access."
        )
    return OpenAI(api_key=key, timeout=60, max_retries=3)


def ask(prompt: str, system: str = "You are a helpful assistant.", model: str = MODEL) -> str:
    """One question in, one text answer out."""
    response = get_client().responses.create(model=model, instructions=system, input=prompt)
    return response.output_text


if __name__ == "__main__":
    print(ask("Reply with exactly: CONNECTED"))
