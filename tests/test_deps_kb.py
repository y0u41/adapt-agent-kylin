import json
import re
from pathlib import Path

KB_PATH = Path(__file__).resolve().parents[1] / "src" / "adapt_agent" / "data" / "deps-kb.json"

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]+$")


def load_kb() -> dict:
    return json.loads(KB_PATH.read_text(encoding="utf-8"))


def test_schema_version_and_minimum_size():
    kb = load_kb()

    assert kb["schema_version"] == 1
    assert len(kb["mappings"]) >= 100


def test_find_package_names_are_unique():
    kb = load_kb()
    names = [item["find_package"].lower() for item in kb["mappings"]]

    assert len(names) == len(set(names))


def test_every_entry_has_valid_apt_packages():
    kb = load_kb()

    for item in kb["mappings"]:
        if "无需安装" in item.get("note", ""):
            # Threads / OpenMP 由工具链提供，允许空 apt，但必须写明原因
            assert item.get("apt") == [], item["find_package"]
            continue
        assert item.get("apt"), item["find_package"]
        for package in item["apt"]:
            assert PACKAGE_RE.match(package), (item["find_package"], package)


def test_pkg_config_modules_are_well_formed():
    kb = load_kb()

    for item in kb["mappings"]:
        for module in item.get("pkg_config", []):
            assert module and " " not in module, (item["find_package"], module)


def test_component_hints_point_at_known_packages():
    kb = load_kb()
    known = {item["find_package"].lower() for item in kb["mappings"]}

    for name in kb.get("component_hints", {}):
        assert name.lower() in known, name


def test_verified_metadata_records_provenance():
    kb = load_kb()
    verified = kb.get("verified") or {}

    assert verified.get("method") == "apt-cache show --no-all-versions"
    assert verified.get("on", "").startswith("Kylin")
    assert "catch2" in verified.get("rejected", [])


def test_common_libraries_are_mapped():
    kb = load_kb()
    table = {item["find_package"].lower(): item for item in kb["mappings"]}

    expected = {
        "png": "libpng-dev",
        "jpeg": "libjpeg-dev",
        "libxml2": "libxml2-dev",
        "sqlite3": "libsqlite3-dev",
        "curl": "libcurl4-openssl-dev",
        "gnutls": "libgnutls28-dev",
        "eigen3": "libeigen3-dev",
        "protobuf": "libprotobuf-dev",
    }
    for name, package in expected.items():
        assert package in table[name]["apt"], name
