from collections.abc import Callable
from dataclasses import dataclass

from pao.ports.model_provider import ModelRequest


@dataclass
class DeterministicFixtureProvider:
    provider_id: str
    provider_version: str
    output_text: str | None = None
    failure: Exception | None = None
    on_generate: Callable[[], None] | None = None
    output_factory: Callable[[ModelRequest], str] | None = None

    def generate(self, request: ModelRequest) -> str:
        if self.on_generate is not None:
            self.on_generate()
        if self.failure is not None:
            raise self.failure
        if self.output_factory is not None:
            return self.output_factory(request)
        if self.output_text is None:
            raise ValueError("fixture provider requires output text or failure")
        return self.output_text
