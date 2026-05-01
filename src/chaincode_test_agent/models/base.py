"""Abstract base class for LLM backends."""

from abc import ABC, abstractmethod
from typing import Any


class LLMBackend(ABC):
    """Base interface for all LLM providers.

    Each backend must implement analyze() for chaincode analysis
    and generate() for test case / code generation.
    """

    @abstractmethod
    async def analyze(self, chaincode_source: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Analyze chaincode source and return structured test case design.

        Args:
            chaincode_source: Full Go chaincode source code.
            context: Optional context (project name, known interfaces, etc.).

        Returns:
            dict with keys:
                - functions: list of detected callable functions
                - test_cases: list of test case specs (name, input, expected_output, branch)
                - uncovered_paths: list of code paths needing coverage
        """

    @abstractmethod
    async def generate(self, analysis: dict[str, Any], chaincode_source: str) -> str:
        """Generate Go test code based on analysis results.

        Args:
            analysis: Output from analyze().
            chaincode_source: Original chaincode source for reference.

        Returns:
            Complete Go test file source code.
        """

    @abstractmethod
    async def chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        """Raw chat completion for flexible prompting.

        Args:
            messages: List of {role, content} message dicts.
            **kwargs: Provider-specific parameters (temperature, max_tokens, etc.).

        Returns:
            Response text from the model.
        """

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable backend name."""
