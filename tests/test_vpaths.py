import os

import pytest

import vpaths

NETWORK_FORMS = [
    r"\\server\share",
    r"\\server\share\wildcards",
    "//server/share",
    "//server/share/wildcards",
    r"\\?\C:\wildcards",
    r"\\?\UNC\server\share",
    "//?/C:/wildcards",
    r"\\.\pipe\x",
    "//./pipe/x",
    r"\/server/share",
    r"/\server\share",
    r"  \\server\share",
]


@pytest.fixture
def no_realpath(monkeypatch):
    """Any realpath call fails the test: a refused value must never be resolved."""
    def boom(path):
        raise AssertionError(f"realpath called on {path!r}")
    monkeypatch.setattr(os.path, "realpath", boom)


@pytest.mark.parametrize("value", NETWORK_FORMS)
def test_is_network_path(value):
    assert vpaths.is_network_path(value)


@pytest.mark.parametrize("value", ["", "/", "a", "/srv/wildcards", "C:\\wildcards", "C:/wildcards", "sub/dir", r"sub\dir", "~/x"])
def test_ordinary_values_are_not_network_paths(value):
    assert not vpaths.is_network_path(value)


@pytest.mark.parametrize("value", NETWORK_FORMS)
def test_contained_refuses_before_realpath(value, tmp_path, no_realpath):
    # the root is a UNC value too: its realpath must not run either
    assert vpaths.contained(value, [str(tmp_path)]) is None
    assert vpaths.contained(value, [value]) is None


@pytest.mark.parametrize("value", NETWORK_FORMS)
def test_safe_join_refuses_before_realpath(value, tmp_path, no_realpath):
    assert vpaths.safe_join(str(tmp_path), value) is None


def test_configured_roots_drop_unc_entries(tmp_path, monkeypatch, no_realpath):
    cfg = tmp_path / "allowed_folders.json"
    cfg.write_text('{"wildcard_dirs": ["//server/share", "\\\\\\\\server\\\\share", "/srv/ok"]}', encoding="utf-8")
    monkeypatch.setattr(vpaths, "CONFIG_FILE", str(cfg))
    assert vpaths._configured("wildcard_dirs") == ["/srv/ok"]


def test_paths_inside_the_root_still_pass(tmp_path):
    root = tmp_path / "wildcards"
    (root / "sub").mkdir(parents=True)
    (root / "sub" / "a.txt").write_text("x", encoding="utf-8")
    real_root = os.path.realpath(root)

    assert vpaths.contained(str(root), [str(root)]) == real_root
    assert vpaths.contained(str(root / "sub" / "a.txt"), [str(root)]) == os.path.realpath(root / "sub" / "a.txt")
    assert vpaths.safe_join(str(root), "sub/a.txt") == os.path.realpath(root / "sub" / "a.txt")
    assert vpaths.safe_join(str(root), "sub\\a.txt") == os.path.realpath(root / "sub" / "a.txt")
    # outside values stay refused by the containment test
    assert vpaths.contained(str(tmp_path), [str(root)]) is None
    assert vpaths.safe_join(str(root), "../x.txt") is None
    assert vpaths.safe_join(str(root), "/etc/passwd") is None
