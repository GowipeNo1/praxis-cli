"""ADR-0001 faithfulness rule — the single source of truth for the CI gate.

A claim is faithful when its `object` is a verbatim substring of its evidence
chunk's text, OR the claim is `structural`: a synthesized identifier that names a
real navigational fact about the source rather than quoting it — a JSON/YAML
`Key_<k>`, a file path (text), or a heading-less "Document Preamble" label. The
`structural` flag is set by the compiler providers at emission; this module is
what makes it load-bearing.
"""
from surfaces.cli.runtime.contracts.claim_contract import ClaimContract


def is_faithful(claim: ClaimContract, chunk_text: str) -> bool:
    """True iff the claim satisfies ADR-0001 against its evidence chunk text."""
    return bool(claim.metadata.get("structural")) or claim.object in chunk_text
