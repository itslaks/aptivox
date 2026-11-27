from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator
import logging
import tiktoken
from app.config import get_settings

logger = logging.getLogger("skilltest.llm")

try:
    _ENCODING = tiktoken.get_encoding("cl100k_base")
except Exception:
    _ENCODING = None


def count_tokens(text: str) -> int:
    if not text:
        return 0
    if _ENCODING is not None:
        try:
            return len(_ENCODING.encode(text))
        except Exception:
            pass
    return max(1, len(text) // 4)


def estimate_cost_usd(prompt_tokens: int, completion_tokens: int) -> float:
    # Conservative blended rate for reporting ($0.15/1M input, $0.60/1M output)
    return round((prompt_tokens * 0.00000015) + (completion_tokens * 0.0000006), 6)


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost: float
    model: str
    provider: str


class LLMProvider(ABC):
    @abstractmethod
    async def generate(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> LLMResult:
        raise NotImplementedError

    @abstractmethod
    async def stream(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> AsyncIterator[dict]:
        raise NotImplementedError


class GeminiProvider(LLMProvider):
    async def generate(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> LLMResult:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        contents = [
            types.Content(
                role="user" if m["role"] == "user" else "model",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            max_output_tokens=max_tokens,
            temperature=0.2,
        )
        resp = client.models.generate_content(model=model, contents=contents, config=config)
        text = resp.text or ""
        usage = getattr(resp, "usage_metadata", None)
        p_tok = getattr(usage, "prompt_token_count", None) or count_tokens(
            system_instruction + "\n".join(m["content"] for m in messages)
        )
        c_tok = getattr(usage, "candidates_token_count", None) or count_tokens(text)
        t_tok = getattr(usage, "total_token_count", None) or (p_tok + c_tok)
        return LLMResult(
            text=text,
            prompt_tokens=int(p_tok),
            completion_tokens=int(c_tok),
            total_tokens=int(t_tok),
            estimated_cost=estimate_cost_usd(int(p_tok), int(c_tok)),
            model=model,
            provider="gemini",
        )

    async def stream(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> AsyncIterator[dict]:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        contents = [
            types.Content(
                role="user" if m["role"] == "user" else "model",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            max_output_tokens=max_tokens,
            temperature=0.2,
        )
        full_text = []
        p_tok = None
        c_tok = None
        t_tok = None
        for chunk in client.models.generate_content_stream(
            model=model, contents=contents, config=config
        ):
            delta = chunk.text or ""
            if delta:
                full_text.append(delta)
                yield {"type": "delta", "text": delta}
            usage = getattr(chunk, "usage_metadata", None)
            if usage:
                p_tok = getattr(usage, "prompt_token_count", p_tok)
                c_tok = getattr(usage, "candidates_token_count", c_tok)
                t_tok = getattr(usage, "total_token_count", t_tok)

        joined = "".join(full_text)
        p_final = int(p_tok or count_tokens(system_instruction + "\n".join(m["content"] for m in messages)))
        c_final = int(c_tok or count_tokens(joined))
        t_final = int(t_tok or (p_final + c_final))
        yield {
            "type": "done",
            "result": LLMResult(
                text=joined,
                prompt_tokens=p_final,
                completion_tokens=c_final,
                total_tokens=t_final,
                estimated_cost=estimate_cost_usd(p_final, c_final),
                model=model,
                provider="gemini",
            ),
        }


class OpenAIProvider(LLMProvider):
    async def generate(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> LLMResult:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        full_msgs = [{"role": "system", "content": system_instruction}] + messages
        resp = client.chat.completions.create(
            model=model,
            messages=full_msgs,
            max_tokens=max_tokens,
            temperature=0.2,
        )
        text = resp.choices[0].message.content or ""
        usage = resp.usage
        p_tok = getattr(usage, "prompt_tokens", None) or count_tokens(
            system_instruction + "\n".join(m["content"] for m in messages)
        )
        c_tok = getattr(usage, "completion_tokens", None) or count_tokens(text)
        t_tok = getattr(usage, "total_tokens", None) or (p_tok + c_tok)
        return LLMResult(
            text=text,
            prompt_tokens=int(p_tok),
            completion_tokens=int(c_tok),
            total_tokens=int(t_tok),
            estimated_cost=estimate_cost_usd(int(p_tok), int(c_tok)),
            model=model,
            provider="openai",
        )

    async def stream(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> AsyncIterator[dict]:
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        full_msgs = [{"role": "system", "content": system_instruction}] + messages
        stream = client.chat.completions.create(
            model=model,
            messages=full_msgs,
            max_tokens=max_tokens,
            temperature=0.2,
            stream=True,
            stream_options={"include_usage": True},
        )
        full_text = []
        p_tok = None
        c_tok = None
        t_tok = None
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                delta = chunk.choices[0].delta.content
                full_text.append(delta)
                yield {"type": "delta", "text": delta}
            if getattr(chunk, "usage", None):
                p_tok = chunk.usage.prompt_tokens
                c_tok = chunk.usage.completion_tokens
                t_tok = chunk.usage.total_tokens

        joined = "".join(full_text)
        p_final = int(p_tok or count_tokens(system_instruction + "\n".join(m["content"] for m in messages)))
        c_final = int(c_tok or count_tokens(joined))
        t_final = int(t_tok or (p_final + c_final))
        yield {
            "type": "done",
            "result": LLMResult(
                text=joined,
                prompt_tokens=p_final,
                completion_tokens=c_final,
                total_tokens=t_final,
                estimated_cost=estimate_cost_usd(p_final, c_final),
                model=model,
                provider="openai",
            ),
        }


class LocalFallbackProvider(LLMProvider):
    """
    Deterministic local assistant used only when no external API key is configured.
    Follows all debug-phase constraints and uses tiktoken for exact token counting.
    """

    def _build_reply(self, messages: list[dict[str, str]], system_instruction: str) -> str:
        last_user = messages[-1]["content"] if messages else ""
        lower_sys = system_instruction.lower()
        lower_user = last_user.lower()

        if "debug_phase: true" in lower_sys:
            if "hint" in lower_user or "why" in lower_user or "what" in lower_user:
                return (
                    "Inspect boundary conditions and slice/loop indices in your return expression. "
                    "Compare the actual output length or index offset against the failing test case."
                )
            return (
                "Check the line modified near the return or comparison expression. "
                "Look for an off-by-one slice (`[:k - 1]` vs `[:k]`), inverted sort sign, or wrong index offset, "
                "and apply the targeted fix in your editor."
            )

        if "top-k" in lower_sys or "frequent" in lower_sys:
            if "python" in lower_sys:
                return (
                    "Use `collections.Counter` and sort by `(-freq, value)` so ties break ascending:\n\n"
                    "```python\n"
                    "from collections import Counter\n\n"
                    "def solve(nums: list[int], k: int) -> list[int]:\n"
                    "    counts = Counter(nums)\n"
                    "    ordered = sorted(counts.items(), key=lambda x: (-x[1], x[0]))\n"
                    "    return [item[0] for item in ordered[:k]]\n"
                    "```"
                )
            return (
                "Count frequencies with a Map, then sort entries by `(b[1] - a[1]) || (a[0] - b[0])` and slice `k`:\n\n"
                "```javascript\n"
                "function solve(nums, k) {\n"
                "  const counts = new Map();\n"
                "  for (const n of nums) counts.set(n, (counts.get(n) || 0) + 1);\n"
                "  return [...counts.entries()]\n"
                "    .sort((a, b) => (b[1] - a[1]) || (a[0] - b[0]))\n"
                "    .slice(0, k)\n"
                "    .map(([v]) => v);\n"
                "}\n"
                "```"
            )

        if "two sum" in lower_sys:
            return (
                "Store seen values to their indices in a dictionary for O(n) lookup:\n\n"
                "```python\n"
                "def solve(nums: list[int], target: int) -> list[int]:\n"
                "    seen = {}\n"
                "    for i, val in enumerate(nums):\n"
                "        need = target - val\n"
                "        if need in seen:\n"
                "            return [seen[need], i]\n"
                "        seen[val] = i\n"
                "    return []\n"
                "```"
            )

        if "valid parentheses" in lower_sys:
            return (
                "Use a stack to track open brackets and verify the stack is empty at the end:\n\n"
                "```python\n"
                "def solve(s: str) -> bool:\n"
                "    pairs = {')': '(', ']': '[', '}': '{'}\n"
                "    stack = []\n"
                "    for ch in s:\n"
                "        if ch in pairs:\n"
                "            if not stack or stack.pop() != pairs[ch]:\n"
                "                return False\n"
                "        else:\n"
                "            stack.append(ch)\n"
                "    return len(stack) == 0\n"
                "```"
            )

        if "lru" in lower_sys:
            return (
                "Use `collections.OrderedDict` with `move_to_end` on access and `popitem(last=False)` on overflow:\n\n"
                "```python\n"
                "from collections import OrderedDict\n\n"
                "def solve(capacity: int, ops: list[list]) -> list[int]:\n"
                "    cache = OrderedDict()\n"
                "    out = []\n"
                "    for op in ops:\n"
                "        if op[0] == 'get':\n"
                "            k = op[1]\n"
                "            if k not in cache:\n"
                "                out.append(-1)\n"
                "            else:\n"
                "                cache.move_to_end(k)\n"
                "                out.append(cache[k])\n"
                "        else:\n"
                "            k, v = op[1], op[2]\n"
                "            if k in cache:\n"
                "                cache.move_to_end(k)\n"
                "            cache[k] = v\n"
                "            if len(cache) > capacity:\n"
                "                cache.popitem(last=False)\n"
                "    return out\n"
                "```"
            )

        return "State the target function signature, edge cases, and time complexity constraint to get a focused snippet."

    async def generate(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> LLMResult:
        text = self._build_reply(messages, system_instruction)
        p_tok = count_tokens(system_instruction + "\n".join(m["content"] for m in messages))
        c_tok = count_tokens(text)
        return LLMResult(
            text=text,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            estimated_cost=estimate_cost_usd(p_tok, c_tok),
            model=model or "local-fallback",
            provider="local",
        )

    async def stream(
        self,
        messages: list[dict[str, str]],
        system_instruction: str,
        model: str,
        api_key: str,
        max_tokens: int = 1024,
    ) -> AsyncIterator[dict]:
        result = await self.generate(messages, system_instruction, model, api_key, max_tokens)
        words = result.text.split(" ")
        for i, word in enumerate(words):
            chunk = word if i == len(words) - 1 else word + " "
            yield {"type": "delta", "text": chunk}
        yield {"type": "done", "result": result}


def get_llm_provider(purpose: str = "candidate") -> tuple[LLMProvider, str, str]:
    """
    Returns (provider_instance, model_name, api_key) configured from .env.
    """
    settings = get_settings()
    if purpose == "candidate":
        api_key = settings.CANDIDATE_AI_API_KEY.strip()
        model = settings.CANDIDATE_AI_MODEL.strip()
    elif purpose == "judge":
        api_key = settings.ADMIN_REVIEWER_AI_API_KEY.strip()
        model = settings.JUDGE_MODEL.strip() or settings.ADMIN_REVIEWER_AI_MODEL.strip()
    else:
        api_key = settings.ADMIN_REVIEWER_AI_API_KEY.strip()
        model = settings.ADMIN_REVIEWER_AI_MODEL.strip()

    if not api_key:
        logger.info("No API key configured for %s AI; using local deterministic provider.", purpose)
        return LocalFallbackProvider(), model or "local-fallback", ""

    provider_name = settings.LLM_PROVIDER.strip().lower()
    if provider_name == "openai":
        return OpenAIProvider(), model or "gpt-4o-mini", api_key
    return GeminiProvider(), model or "gemini-2.5-flash", api_key
