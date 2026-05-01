"""Anthropic Claude API backend adapter."""

from typing import Any
import anthropic
from .base import LLMBackend


class ClaudeBackend(LLMBackend):
    """Anthropic Claude API integration."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "claude-sonnet-4-20250514",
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
        self.client = anthropic.AsyncAnthropic(**client_kwargs)

    @property
    def name(self) -> str:
        return f"Claude ({self.model})"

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

        import json
        cleaned = response.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            if "```" in lines[0]:
                cleaned = "\n".join(lines[1:])
            if lines[-1].strip() == "```":
                cleaned = "\n".join(lines[:-1])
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

        cleaned = response.strip()
        if cleaned.startswith("```go"):
            cleaned = cleaned[5:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        return cleaned.strip()

    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        # Claude uses a different message format (no system in messages array)
        system_msg = ""
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                user_messages.append({"role": msg["role"], "content": msg["content"]})

        response = await self.client.messages.create(
            model=self.model,
            system=system_msg,
            messages=user_messages,
            temperature=kwargs.get("temperature", self.temperature),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
        )
        return response.content[0].text if response.content else ""
