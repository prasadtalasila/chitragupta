from chitragupta.core import version


class TestVersion:
    def test_it_reports_the_installed_distribution(self):
        assert version.installed_version() != ""

    def test_an_uninstalled_distribution_is_not_fatal(self, monkeypatch):
        import importlib.metadata as md

        def raise_missing(_name):
            raise md.PackageNotFoundError("chitragupta-cli")

        monkeypatch.setattr(md, "version", raise_missing)
        assert version.installed_version() == "unknown"
