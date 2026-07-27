import sys
import click

class CLIError(click.ClickException):
    """Base Praxis CLI Exception."""
    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        self.exit_code = exit_code

class ConfigurationError(CLIError):
    """Exception raised for configuration failures."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=3)

class WorkspaceError(CLIError):
    """Exception raised for workspace errors."""
    def __init__(self, message: str, exit_code: int = 4):
        super().__init__(message, exit_code=exit_code)

class WorkspaceAlreadyExistsError(WorkspaceError):
    """Exception raised when workspace already exists."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=4)

class WorkspaceNotFoundError(WorkspaceError):
    """Exception raised when workspace cannot be found."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=4)

class WorkspaceActiveError(WorkspaceError):
    """Exception raised when operation is not allowed on active workspace."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=5)

class ValidationError(CLIError):
    """Exception raised for validation failures."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=5)

class WorkspaceValidationError(ValidationError):
    """Exception raised for invalid workspace validation parameter values."""
    pass

class RepositoryError(CLIError):
    """Base exception for repository errors."""
    def __init__(self, message: str, exit_code: int = 6):
        super().__init__(message, exit_code=exit_code)

class RepositoryAlreadyExistsError(RepositoryError):
    """Exception raised when a repository is already registered."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=6)

class RepositoryNotFoundError(RepositoryError):
    """Exception raised when a registered repository cannot be found."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=6)

class RepositoryValidationError(RepositoryError):
    """Exception raised when a repository path fails validation."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=7)

class RepositoryNotGitError(RepositoryValidationError):
    """Exception raised when a path does not contain a .git directory."""
    def __init__(self, message: str):
        super().__init__(message)


class RepositoryScanError(CLIError):
    """Exception raised when a repository scan fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=8)

class IgnoreResolutionError(CLIError):
    """Exception raised when ignore file parsing fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=9)

class LanguageDetectionError(CLIError):
    """Exception raised for unexpected language detection failures."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=9)

class BinaryFileError(CLIError):
    """Raised internally when a file is detected as binary and must be skipped."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=0)


class ParserError(CLIError):
    """Exception raised when a parser fails to process a file."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=10)

class EncodingError(CLIError):
    """Exception raised when file encoding cannot be resolved."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=10)

class DocumentBuildError(CLIError):
    """Exception raised when document IR construction fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=10)

class ParserNotFoundError(CLIError):
    """Exception raised when no parser is registered for a language."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=11)

class DocumentValidationError(CLIError):
    """Exception raised when a DocumentContract fails integrity validation."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=11)


class ChunkError(CLIError):
    """Exception raised when a chunker fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=12)

class ChunkBuildError(CLIError):
    """Exception raised when chunk processing fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=12)

class ChunkerNotFoundError(CLIError):
    """Exception raised when no chunker is resolved for a document."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=13)

class ChunkValidationError(CLIError):
    """Exception raised when a ChunkContract fails validation."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=13)


class CompilerError(CLIError):
    """Exception raised when compilation fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=14)

class CompilerBuildError(CLIError):
    """Exception raised when knowledge compilation builds fail."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=14)

class CompilerNotFoundError(CLIError):
    """Exception raised when no compiler is resolved for a language."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=15)

class CompilerValidationError(CLIError):
    """Exception raised when compiled knowledge fails validation."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=15)


class IndexBuildError(CLIError):
    """Exception raised when index creation or update fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=16)

class IndexValidationError(CLIError):
    """Exception raised when an IndexContract fails validation."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=16)

class ProviderNotFoundError(CLIError):
    """Exception raised when an expected index provider is missing."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=17)

class DuplicateSymbolError(CLIError):
    """Exception raised when a duplicate symbol is detected in the registry."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=17)

class ManifestError(CLIError):
    """Exception raised for manifest read/write/build failures (scan or index)."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=18)

class VersionMismatchError(CLIError):
    """Exception raised when schema or compiler version checks fail."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=18)


class GraphValidationError(CLIError):
    """Exception raised when graph validation fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=19)

class GraphIntegrityError(CLIError):
    """Exception raised when graph integrity constraint checks fail."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=19)

class DuplicateNodeError(CLIError):
    """Exception raised when a duplicate node is added to the graph."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=20)

class DuplicateEdgeError(CLIError):
    """Exception raised when a duplicate edge is added to the graph."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=20)

class MissingEvidenceError(CLIError):
    """Exception raised when a node or edge refers to missing evidence."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=21)

class InvalidRelationshipError(CLIError):
    """Exception raised when an invalid relationship kind is used."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=21)


class RetrievalError(CLIError):
    """Exception raised when retrieval execution fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=22)

class PlannerError(CLIError):
    """Exception raised when search query planning fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=22)

class RankingError(CLIError):
    """Exception raised when ranking or score normalization fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=23)

class ContextBuildError(CLIError):
    """Exception raised when context assembly fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=24)

class ScoreError(CLIError):
    """Exception raised when individual query result scoring fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=24)


class PolicyError(CLIError):
    """Exception raised when policy parsing or execution fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=25)

class PolicyValidationError(CLIError):
    """Exception raised when policy schema verification fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=25)

class RuleEvaluationError(CLIError):
    """Exception raised when rule execution fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=26)

class ViolationError(CLIError):
    """Exception raised when violation creation or linkage fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=26)

class ProviderError(CLIError):
    """Exception raised when a provider (retrieval, policy, etc.) is missing or fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=27)

class PolicyRuntimeError(CLIError):
    """Exception raised when policy runtime encounters system errors."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=27)


class WorkflowError(CLIError):
    """Exception raised when workflow parsing or execution fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=28)

class WorkflowValidationError(CLIError):
    """Exception raised when workflow schema or DAG validation fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=28)

class TaskExecutionError(CLIError):
    """Exception raised when workflow task execution fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=29)

class DependencyResolutionError(CLIError):
    """Exception raised when topological sort detects cycles or missing dependencies."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=29)

class SchedulerError(CLIError):
    """Exception raised when workflow scheduling configuration fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=30)

class WorkflowRuntimeError(CLIError):
    """Exception raised when workflow runtime system errors occur."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=30)


class EventError(CLIError):
    """Exception raised when event parsing or dispatch fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=31)

class EventValidationError(CLIError):
    """Exception raised when event metadata or payload validation fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=31)

class EventDispatchError(CLIError):
    """Exception raised when subscriber notification fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=32)

class EventReplayError(CLIError):
    """Exception raised when historical event replay fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=32)

class EventRuntimeError(CLIError):
    """Exception raised when event runtime system errors occur."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=33)


class MemoryError(CLIError):
    """Exception raised when memory layer operations fail."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=34)

class MemoryWriteError(CLIError):
    """Exception raised when a memory record cannot be written."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=34)

class MemoryReadError(CLIError):
    """Exception raised when memory records cannot be loaded."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=35)

class MemoryQueryError(CLIError):
    """Exception raised when a memory query fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=35)

class MemoryRuntimeError(CLIError):
    """Exception raised when memory runtime system errors occur."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=36)


class ContextError(CLIError):
    """Exception raised when context assembly fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=37)

class ContextBuildError(CLIError):
    """Exception raised when ContextBuilder fails to assemble a package."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=37)

class ContextAssemblyError(CLIError):
    """Exception raised when a specific source assembly step fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=38)

class ContextQueryError(CLIError):
    """Exception raised when a context query is invalid or malformed."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=38)

class ContextRuntimeError(CLIError):
    """Exception raised when context runtime system errors occur."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=39)


class ConnectorError(CLIError):
    """Exception raised when a connector dispatch fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=40)

class ConnectorConfigError(CLIError):
    """Exception raised when a connector is missing a key or has bad config."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=40)

class FormatterError(CLIError):
    """Exception raised when a PromptFormatter fails to format a package."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=41)

class ConnectorTimeoutError(CLIError):
    """Exception raised when a model call times out."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=41)

class ConnectorRuntimeError(CLIError):
    """Exception raised when the connector runtime system encounters an error."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=42)

class ResponseError(CLIError):
    """Exception raised when response processing fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=43)

class ResponseParseError(CLIError):
    """Exception raised when response parsing fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=43)

class ResponseValidationError(CLIError):
    """Exception raised when response validation fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=44)

class ResponseRoutingError(CLIError):
    """Exception raised when response routing fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=44)

class ResponseRuntimeError(CLIError):
    """Exception raised when the response runtime system encounters an error."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=45)

class DXError(CLIError):
    """Exception raised when a DX-layer command (init/sync/ask/status) fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=46)

class DXInitError(CLIError):
    """Exception raised when praxis init fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=46)

class DXSyncError(CLIError):
    """Exception raised when praxis sync fails."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=47)

class DiagnosticError(CLIError):
    """Exception raised when praxis doctor encounters an unrecoverable error."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=48)






class IdentityError(CLIError):
    """Exception raised when identity operations fail."""
    def __init__(self, message: str):
        super().__init__(message, exit_code=49)

class IdentityNotFoundError(IdentityError):
    """Exception raised when no local identity exists."""
    def __init__(self, message: str = "No identity found. Run `praxis login`."):
        super().__init__(message)

class IdentityAlreadyExistsError(IdentityError):
    """Exception raised when an identity already exists."""
    def __init__(self, message: str = "Identity already exists. Run `praxis logout` first."):
        super().__init__(message)


# Brain and connect errors are raised by the shared core (praxis), which is
# deliberately free of any CLI framework, so they cannot subclass ClickException.
# Re-bound here so a single name works whichever layer raises; `main.py` maps
# them to these exit codes at the process boundary.
from praxis.errors import BrainError, ConnectError, PraxisError  # noqa: F401,E402

CORE_ERROR_EXIT_CODES = {ConnectError: 50, BrainError: 51}


def core_exit_code(exc: PraxisError) -> int:
    for kind, code in CORE_ERROR_EXIT_CODES.items():
        if isinstance(exc, kind):
            return code
    return 1
