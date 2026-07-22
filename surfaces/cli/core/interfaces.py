import pathlib
from enum import Enum
from typing import Protocol, Dict, Any, Optional, List, runtime_checkable

class ConfigurationProvider(Protocol):
    def load(self) -> Dict[str, Any]:
        """Load raw configuration dictionary."""
        ...
    def save(self, data: Dict[str, Any]) -> None:
        """Save configuration dictionary."""
        ...


class ResourceKind(str, Enum):
    """
    Canonical resource types recognized by the Praxis Resource Registry.

    Currently only REPOSITORY is implemented (Sprint 32).
    Future sprints will introduce additional providers keyed by these kinds.

    Roadmap:
        REPOSITORY    → RepositoryProvider    (Sprint 32 — done)
        COMPANY_BRAIN → CompanyBrainProvider  (Sprint 33)
        POLICY        → PolicyProvider        (Sprint 34)
        MCP_ENDPOINT  → McpEndpointProvider   (Sprint 34)
        MEMORY        → MemoryProvider        (Sprint 35)
        CONNECTOR     → ConnectorProvider     (Sprint 35)
        SECRET        → SecretProvider        (future)
    """
    REPOSITORY    = "repository"
    COMPANY_BRAIN = "company_brain"
    POLICY        = "policy"
    MCP_ENDPOINT  = "mcp_endpoint"
    MEMORY        = "memory"
    CONNECTOR     = "connector"
    SECRET        = "secret"


@runtime_checkable
class ResourceProvider(Protocol):
    """
    Protocol that every resource provider must satisfy.

    A resource provider manages a collection of named resources of a
    specific ResourceKind within a workspace. RepositoryService is the
    first concrete implementation.

    When the Resource Registry is introduced (post-Sprint 35), the
    Container will resolve providers by ResourceKind and the CLI's
    `praxis resource` command group will delegate to them uniformly.
    """

    resource_kind: ResourceKind

    def list_resources(self) -> List[Any]:
        """Return all registered resources of this kind."""
        ...

    def register(self, **kwargs) -> Any:
        """Register a new resource. Kwargs are provider-specific."""
        ...

    def unregister(self, name: str) -> None:
        """Remove a registered resource by name."""
        ...

