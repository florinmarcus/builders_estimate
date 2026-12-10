"""Phone PNGs of the docs' Mermaid diagrams, and a check that none has drifted. Ported from planning-harvest.

Each design document's FIRST Mermaid block is drawn to architecture/img/<doc>.png; ARCHITECTURE.md's blocks, in
order, to arch-context, arch-containers and arch-layers (as many as it has). architecture/img/diagrams.sha256 holds
the sha256 of each source block next to its PNG name. Other pictures (trial screenshots in img/trial/) are not covered.

  python3 tools/render_diagrams.py --check     # exit 1 if a block changed and its PNG was not redrawn (CI, push gate)
  python3 tools/render_diagrams.py             # redraw the drifted ones, then update the hashes
  python3 tools/render_diagrams.py --all       # redraw every one

The check needs only Python (it compares hashes). Drawing needs the Mermaid CLI: MMDC (default: npx -y -p
@mermaid-js/mermaid-cli@11.4.2 mmdc, so Node and npm) and a Chromium for it: PUPPETEER_EXECUTABLE_PATH, else the
first of CHROMES that exists, else the one mmdc downloads. Pillow, if installed, shrinks pictures over 1300 px wide
to 1200 px. No Mermaid CLI: the drawing stops with a plain message and exit 3; the check still works."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "tools" / "mermaid" / "config.json"
ARCH_VIEWS = ("arch-context", "arch-containers", "arch-layers")
SKIP: set[str] = set()           # doc stems whose PNGs are drawn another way (none yet)
MMDC = "npx -y -p @mermaid-js/mermaid-cli@11.4.2 mmdc"
CHROMES = ("/opt/pw-browsers/chromium", "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome")
NO_RENDERER = 3


class RendererMissing(RuntimeError):
    """The Mermaid CLI (or Node) is not installed here."""


def img(root: Path = ROOT) -> Path:
    return root / "architecture" / "img"


def manifest(root: Path = ROOT) -> Path:
    return img(root) / "diagrams.sha256"


def blocks(text: str) -> list[str]:
    return re.findall(r"```mermaid\n(.*?)```", text, re.S)


def sources(root: Path = ROOT) -> dict[str, str]:
    """PNG name -> Mermaid source."""
    out: dict[str, str] = {}
    for doc in sorted((root / "architecture" / "design").glob("*.md")):
        if doc.stem in SKIP:
            continue
        found = blocks(doc.read_text())
        if found:
            out[doc.stem + ".png"] = found[0]
    arch = root / "architecture" / "ARCHITECTURE.md"
    if arch.exists():
        for name, src in zip(ARCH_VIEWS, blocks(arch.read_text())):
            out[name + ".png"] = src
    return out


def digest(src: str) -> str:
    return hashlib.sha256(src.encode()).hexdigest()


def stored(root: Path = ROOT) -> dict[str, str]:
    m = manifest(root)
    if not m.exists():
        return {}
    return {name: h for h, name in (line.split(None, 1) for line in m.read_text().splitlines() if line.strip())}


def drifted(root: Path = ROOT) -> list[str]:
    """PNG names whose source block changed since it was drawn, or whose PNG is missing."""
    have = stored(root)
    return [name for name, src in sources(root).items()
            if have.get(name) != digest(src) or not (img(root) / name).exists()]


def _width(png: Path) -> int:
    return struct.unpack(">I", png.read_bytes()[16:20])[0]


def chrome() -> str | None:
    """The Chromium mmdc should use: PUPPETEER_EXECUTABLE_PATH, else a known local one, else None (mmdc's own)."""
    if os.environ.get("PUPPETEER_EXECUTABLE_PATH"):
        return os.environ["PUPPETEER_EXECUTABLE_PATH"]
    return next((c for c in CHROMES if Path(c).exists()), None)


def render(name: str, src: str, root: Path = ROOT, runner=subprocess.run) -> None:
    """Draw one block to architecture/img/<name>, about 1000-1200 px wide. Raises RendererMissing without mmdc."""
    mmdc = shlex.split(os.environ.get("MMDC", MMDC))
    out = img(root) / name
    out.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    with tempfile.TemporaryDirectory() as tmp:
        inp = Path(tmp) / "in.mmd"
        inp.write_text(src)
        extra = []
        exe = chrome()
        if exe:
            env["PUPPETEER_SKIP_DOWNLOAD"] = "1"                 # use this browser, do not fetch one
            pp = Path(tmp) / "pp.json"
            pp.write_text(json.dumps({"executablePath": exe, "args": ["--no-sandbox", "--headless"]}))
            extra = ["-p", str(pp)]

        def run(scale: int) -> None:
            try:
                runner(mmdc + extra + ["-c", str(CONFIG), "-i", str(inp), "-o", str(out), "-s", str(scale),
                                       "-b", "white"], check=True, capture_output=True, env=env)
            except FileNotFoundError as e:
                raise RendererMissing(f"{mmdc[0]} not found") from e
        run(1)
        scale = max(1, min(3, math.ceil(1000 / _width(out))))      # about 1000-1200 px wide for the phone
        if scale > 1:
            run(scale)
    try:
        from PIL import Image
        im = Image.open(out)
        if im.width > 1300:
            im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS).save(out)
    except ImportError:
        pass


def write_manifest(root: Path = ROOT) -> None:
    manifest(root).parent.mkdir(parents=True, exist_ok=True)
    manifest(root).write_text("".join(f"{digest(src)}  {name}\n" for name, src in sorted(sources(root).items())))


def main(argv: list[str], root: Path = ROOT) -> int:
    if "--check" in argv:
        bad = drifted(root)
        for name in bad:
            print(f"drifted: architecture/img/{name} (redraw: python3 tools/render_diagrams.py)")
        print("diagram check:", "ok" if not bad else f"{len(bad)} drifted")
        return 1 if bad else 0
    src = sources(root)
    todo = list(src) if "--all" in argv else drifted(root)
    for name in todo:
        try:
            render(name, src[name], root)
        except RendererMissing as e:
            print(f"cannot draw diagrams here: {e}. Install Node (npx) or set MMDC to a mermaid-cli mmdc; "
                  "the --check still works without it.")
            return NO_RENDERER
        except subprocess.CalledProcessError as e:
            err = (e.stderr or b"").decode(errors="ignore").strip().splitlines()[-3:]
            print(f"could not draw {name}: " + " | ".join(err))
            return 1
        print("drew", name)
    write_manifest(root)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
