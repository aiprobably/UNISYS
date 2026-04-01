from importlib import import_module
from typing import Optional


class PromptLoader:
    SUPPORTED_AGENTS = {"planner", "fuzzer", "executor", "detector", "reporter"}

    def __init__(self, version: str = "v1") -> None:
        self.version = version

    def load(self, agent_name: str) -> str:
        if agent_name not in self.SUPPORTED_AGENTS:
            raise ValueError(
                f"Unknown agent '{agent_name}'. "
                f"Valid agents: {sorted(self.SUPPORTED_AGENTS)}"
            )

        module_path = f"prompts.{self.version}.{agent_name}"
        try:
            module = import_module(module_path)
        except ModuleNotFoundError as exc:
            raise ModuleNotFoundError(
                f"Prompt module not found: '{module_path}'. "
                f"Make sure prompts/{self.version}/{agent_name}.py exists."
            ) from exc

        if not hasattr(module, "SYSTEM_PROMPT"):
            raise AttributeError(
                f"Module '{module_path}' has no SYSTEM_PROMPT attribute."
            )

        prompt: str = module.SYSTEM_PROMPT
        if not prompt or not prompt.strip():
            raise ValueError(f"SYSTEM_PROMPT in '{module_path}' is empty.")

        return prompt

    def list_available(self) -> list[str]:
        return sorted(self.SUPPORTED_AGENTS)

    def __repr__(self) -> str:
        return f"PromptLoader(version={self.version!r})"
