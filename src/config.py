import os
import time

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

MAX_RETRIES = 5
BASE_DELAY = 10  # seconds

MODEL = "Qwen/Qwen2.5-72B-Instruct"


def get_llm(temperature: float = 0.7) -> ChatOpenAI:
    return ChatOpenAI(
        model=MODEL,
        base_url="https://router.huggingface.co/v1",
        api_key=os.environ["HUGGINGFACEHUB_API_TOKEN"],
        temperature=max(temperature, 0.01),
        max_tokens=4096,
    )


def invoke_with_retry(llm, messages) -> str:
    """Invoke the LLM with automatic retry on rate-limit (429) errors."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = llm.invoke(messages)
            return response.content
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "RESOURCE_EXHAUSTED" in error_str:
                delay = BASE_DELAY * attempt
                print(
                    f"  ⏳ Rate limited (attempt {attempt}/{MAX_RETRIES}). "
                    f"Waiting {delay}s..."
                )
                time.sleep(delay)
            else:
                raise
    raise RuntimeError(f"Failed after {MAX_RETRIES} retries due to rate limiting.")
