from types import SimpleNamespace

from adapt_agent.resolver import diagnose_build_packages, kb_lookup, repair_configure


def test_diagnose_build_packages_maps_header_and_lib():
    packages = diagnose_build_packages(
        "fatal error: botan-2/botan/botan.h: No such file\n"
        "/usr/bin/ld: cannot find -lz\n"
    )
    assert "libbotan-2-dev" in packages
    assert "zlib1g-dev" in packages


def test_diagnose_build_packages_unknown_returns_empty():
    assert diagnose_build_packages("some random error\n") == []


def test_kb_lookup_case_insensitive():
    kb = {"mappings": [{"find_package": "Qt5", "apt": ["qtbase5-dev"]}]}
    assert kb_lookup(kb, "qt5") == kb["mappings"][0]
    assert kb_lookup(kb, "missing") is None


class FakePipe:
    def __init__(self):
        self.opt = SimpleNamespace(
            no_rule_repair=False,
            install_deps=True,
            dry_run=False,
            skip_install_packages=[],
        )
        self.kb = {}
        self.decisions = []

    def record_decision(self, action, target, evidence, expected, result="pending"):
        self.decisions.append((action, target, result))

    def apt_install(self, packages, log_name):
        raise AssertionError("不应装包")


def test_repair_configure_disables_coverage():
    pipe = FakePipe()
    args = ["-DWITH_COVERAGE=ON"]
    result = SimpleNamespace(tail="gcovr not found! Aborting...")

    assert repair_configure(pipe, result, args) is True
    assert args == []
    assert pipe.decisions == [("set_cmake_option", "WITH_COVERAGE=OFF", "pending")]


def test_repair_configure_uses_kb_error_rules():
    from types import SimpleNamespace

    pipe = FakePipe()
    pipe.apt_install = lambda packages, log_name: SimpleNamespace(ok=True)
    result = SimpleNamespace(tail="libusb-1.0 dev package required")

    assert repair_configure(pipe, result, []) is True
    assert pipe.decisions == [("install_package", "libusb-1.0-0-dev", "ok")]


def test_install_dependencies_dry_run_skips():
    from adapt_agent.resolver import install_dependencies

    pipe = FakePipe()
    pipe.opt.dry_run = True
    pipe.plan = SimpleNamespace(install_packages=["zlib1g-dev"])
    pipe.profile = SimpleNamespace()
    pipe.marks = []
    pipe.mark = lambda name, status, **kwargs: pipe.marks.append((name, status, kwargs))

    install_dependencies(pipe)

    assert pipe.marks == [("install", "skipped", {"reason": "dry-run"})]
