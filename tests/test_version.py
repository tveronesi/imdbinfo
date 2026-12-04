import importlib
import importlib.metadata

import pytest

import imdbinfo
from imdbinfo._version import __version__ as source_version


@pytest.mark.parametrize("installed_version", [None, "999.0.0"])
def test_version_comes_from_source(monkeypatch, installed_version):
    def metadata_version(name):
        if installed_version is None:
            raise importlib.metadata.PackageNotFoundError(name)
        return installed_version

    monkeypatch.setattr(importlib.metadata, "version", metadata_version)
    importlib.reload(imdbinfo)

    assert imdbinfo.__version__ == source_version
    assert imdbinfo.version == source_version
    assert "version" in imdbinfo.__all__
    assert source_version != "unknown"
