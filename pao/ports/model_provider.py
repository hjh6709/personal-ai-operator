from dataclasses import dataclass
from typing import Protocol


class ModelProviderUnavailable(RuntimeError):
    pass


class ModelProviderTimeout(ModelProviderUnavailable):
    pass


@dataclass(frozen=True)
class ModelRequest:
    task_context: str
    repository_context: str


class ModelProvider(Protocol):
    provider_id: str
    provider_version: str

    def generate(self, request: ModelRequest) -> str: ...
