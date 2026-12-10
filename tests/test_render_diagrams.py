"""Phone PNGs of the docs' Mermaid diagrams (tools/render_diagrams.py): which blocks, the hash check, and a clean
stop when the Mermaid CLI is missing. No real drawing here: a fake runner writes a tiny PNG."""
import importlib.util
import struct
import subprocess
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("render_diagrams", ROOT / "tools" / "render_diagrams.py")
rd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rd)


def png(width: int = 1100, height: int = 10) -> bytes:
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\x00" + b"\xff" * width * 3 for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def repo(tmp_path):
    (tmp_path / "architecture" / "design").mkdir(parents=True)
    (tmp_path / "architecture" / "design" / "loop.md").write_text(
        "# Loop\n\n```mermaid\nflowchart LR\n a --> b\n```\n\n```mermaid\nflowchart LR\n c --> d\n```\n")
    (tmp_path / "architecture" / "design" / "plain.md").write_text("# No diagram\n")
    (tmp_path / "architecture" / "ARCHITECTURE.md").write_text("# A\n\n```mermaid\nflowchart LR\n x --> y\n```\n")
    return tmp_path


def fake_mmdc(cmd, **kw):
    Path(cmd[cmd.index("-o") + 1]).write_bytes(png())
    return subprocess.CompletedProcess(cmd, 0, b"", b"")


def test_sources_take_each_docs_first_block_and_the_architecture_views(tmp_path):
    src = rd.sources(repo(tmp_path))
    assert set(src) == {"loop.png", "arch-context.png"}
    assert "a --> b" in src["loop.png"] and "c --> d" not in src["loop.png"]


def test_check_finds_drift_until_drawn(tmp_path):
    root = repo(tmp_path)
    assert sorted(rd.drifted(root)) == ["arch-context.png", "loop.png"]       # nothing drawn yet
    assert rd.main(["--check"], root) == 1
    for name, src in rd.sources(root).items():
        rd.render(name, src, root, runner=fake_mmdc)
    rd.write_manifest(root)
    assert rd.drifted(root) == [] and rd.main(["--check"], root) == 0
    (root / "architecture" / "design" / "loop.md").write_text("# Loop\n\n```mermaid\nflowchart LR\n a --> z\n```\n")
    assert rd.drifted(root) == ["loop.png"]                                    # changed source: redraw it


def test_no_mermaid_cli_stops_with_a_plain_message(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MMDC", "no-such-mmdc-here")
    assert rd.main([], repo(tmp_path)) == rd.NO_RENDERER
    assert "cannot draw diagrams here" in capsys.readouterr().out
    assert rd.main(["--check"], tmp_path) == 1                                 # the check still runs


def test_the_repo_has_a_hash_line_for_every_png_it_lists():
    for name in rd.stored(ROOT):
        assert (rd.img(ROOT) / name).exists(), name
