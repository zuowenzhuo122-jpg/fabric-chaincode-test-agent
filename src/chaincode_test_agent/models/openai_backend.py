"""OpenAI API backend adapter."""

from typing import Any
import openai
from .base import LLMBackend


class OpenAIBackend(LLMBackend):
    """OpenAI API integration (GPT-4o and compatible models)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gpt-4o",
        base_url: str | None = None,
        temperature: float = 0.2,
        max_tokens: int = 8192,
    ):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        client_kwargs: dict[str, Any] = {}
        if api_key:
            client_kwargs["api_key"] = api_key
        if base_url:
            client_kwargs["base_url"] = base_url
        self.client = openai.AsyncOpenAI(**client_kwargs)

    @property
    def name(self) -> str:
        return f"OpenAI ({self.model})"

    async def analyze(self, chaincode_source: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        context_info = f"\nAdditional context: {context}" if context else ""
        system_prompt = """You are an expert Hyperledger Fabric chaincode analyst.
Analyze the provided Go chaincode source code deeply. Your task:

1. Identify all exported functions and their signatures
2. Map the business logic flow for each function
3. Identify all branching conditions (if/else, switch, error checks)
4. Design comprehensive test cases that cover every branch and edge case
5. Note any complex validation logic, state transitions, or business rules

Respond ONLY with a valid JSON object in this exact format:
{
  "functions": [{"name": "...", "description": "...", "args": ["..."], "returns": ["..."]}],
  "test_cases": [{"name": "...", "function": "...", "description": "...", "args": {...}, "expected": "...", "branch": "..."}],
  "uncovered_paths": [{"description": "...", "line_hint": "..."}]
}"""

        user_prompt = f"Analyze this Fabric chaincode source code:{context_info}\n\n```go\n{chaincode_source}\n```"

        response = await self.chat([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])

        # Parse JSON response
        import json
        # Strip markdown code fences if present
        cleaned = response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1].rsplit("\n", 1)[0] if "\n" in cleaned else cleaned[3:-3]
        cleaned = cleaned.strip()
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
        return json.loads(cleaned)

    async def generate(self, analysis: dict[str, Any], chaincode_source: str) -> str:
        import json
        system_prompt = """You are an expert Go test code generator for Hyperledger Fabric chaincode.
Generate comprehensive Go test files using table-driven tests and mockstub.

Rules:
- Use table-driven test pattern with []struct{...} test cases
- Use chaincode.MockStub for all testing
- Include TestInit, TestInvoke for each chaincode function
- Cover success, failure, and edge case scenarios
- Add descriptive test case names
- Use proper Go conventions and formatting
- Import the actual chaincode package

Output ONLY the Go test code, nothing else."""

        user_prompt = f"""Generate a Go test file for this chaincode based on the following analysis:

Analysis:
{json.dumps(analysis, indent=2, ensure_ascii=False)}

Chaincode source:
```go
{chaincode_source}
```"""

        response = await self.chat([
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ])

        # Strip markdown code fences if present
        cleaned = response.strip()
        if cleaned.startswith("```go"):
            cleaned = cleaned[5:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        return cleaned.strip()

    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=kwargs.get("temperature", self.temperature),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
        )
        return response.choices[0].message.content or ""
