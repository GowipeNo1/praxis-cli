"""Tests for IndexManager — Sprint 37."""
import pytest
from unittest.mock import MagicMock

from surfaces.cli.runtime.index.manager import IndexManager
from surfaces.cli.runtime.index.providers.vector import VectorProvider
from surfaces.cli.core.errors import ProviderNotFoundError


class TestIndexManager:
    def test_register_and_get(self):
        mgr = IndexManager()
        prov = MagicMock()
        prov.index_name = "mock-index"
        mgr.register(prov)
        assert mgr.get("mock-index") == prov

    def test_get_missing_raises(self):
        mgr = IndexManager()
        with pytest.raises(ProviderNotFoundError):
            mgr.get("ghost")

    def test_providers_list(self):
        mgr = IndexManager()
        prov = MagicMock()
        prov.index_name = "a"
        mgr.register(prov)
        assert mgr.providers() == ["a"]
