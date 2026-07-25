"""ADR-0001 faithfulness gate — every compiler claim's object is either a
verbatim substring of its evidence chunk OR flagged `structural`.

This is what makes the providers' `structural` flag load-bearing: strip the flag
from a synthesized-identifier claim and this gate fails (see the teeth tests).
"""
from dataclasses import replace

from surfaces.cli.runtime.contracts.chunk_contract import ChunkContract
from surfaces.cli.runtime.compiler.faithfulness import is_faithful
from surfaces.cli.runtime.compiler.providers.text import TextCompiler
from surfaces.cli.runtime.compiler.providers.markdown import MarkdownCompiler
from surfaces.cli.runtime.compiler.providers.source import SourceCompiler
from surfaces.cli.runtime.compiler.providers.json import JsonCompiler
from surfaces.cli.runtime.compiler.providers.yaml import YamlCompiler


def _chunk(text: str, meta: dict, lang: str, path: str = "f") -> ChunkContract:
    return ChunkContract(
        id="c1", document_id="d1", workspace="ws", repository="repo",
        path=path, language=lang, index=0, start_line=1, end_line=1,
        checksum="h", text=text, metadata=meta,
    )


# (provider, chunk) pairs covering every claim-emitting registered provider.
_CASES = [
    (MarkdownCompiler(), _chunk("## Overview\nbody", {"heading": "## Overview"}, "markdown")),
    (MarkdownCompiler(), _chunk("no heading here", {}, "markdown")),          # -> "Document Preamble"
    (JsonCompiler(), _chunk('{"port": 8080}', {"key": "port"}, "json")),      # -> "Key_port"
    (YamlCompiler(), _chunk("port: 8080", {"key": "port"}, "yaml")),          # -> "Key_port"
    (TextCompiler(), _chunk("plain body", {}, "unknown")),                    # -> object is the path
    (SourceCompiler(), _chunk("def greet(name):\n    pass",
                              {"declaration": "def greet(name):"}, "python")),  # -> "greet", verbatim
]


def test_every_provider_claim_is_faithful():
    for provider, chunk in _CASES:
        _, claims, _ = provider.compile_chunk(chunk, "ws")
        for c in claims:
            assert is_faithful(c, chunk.text), \
                f"{provider.compiler_name} claim {c.object!r} violates ADR-0001"


def test_gate_has_teeth_when_structural_flag_removed():
    # A synthesized-identifier claim is faithful ONLY because of the flag —
    # strip it and the gate must fail (proving the flag is load-bearing).
    _, claims, _ = JsonCompiler().compile_chunk(
        _chunk('{"port": 8080}', {"key": "port"}, "json"), "ws")
    c = claims[0]
    assert is_faithful(c, "{\"port\": 8080}")                 # with flag: ok
    assert not is_faithful(replace(c, metadata={}), "{\"port\": 8080}")  # without: caught


def test_verbatim_object_needs_no_flag():
    # source identifier is a real quote, faithful without any structural flag
    _, claims, _ = SourceCompiler().compile_chunk(
        _chunk("def greet(name):\n    pass", {"declaration": "def greet(name):"}, "python"), "ws")
    c = claims[0]
    assert c.metadata.get("structural") is None
    assert is_faithful(c, "def greet(name):\n    pass")
    assert not is_faithful(c, "unrelated text")               # and it genuinely checks
