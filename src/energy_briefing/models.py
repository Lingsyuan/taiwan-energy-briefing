from dataclasses import dataclass


@dataclass(frozen=True)
class SourceItem:
    title: str
    url: str
    source: str
    category: str
    published_at: str = ""
    description: str = ""

    @property
    def key(self) -> str:
        return self.url