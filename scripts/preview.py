"""Generate the static site. Never modify the API's index page."""

from pathlib import Path
from shutil import copytree


def build():
    source = Path("app/static")
    output = Path("dist")
    copytree(source, output / "static", dirs_exist_ok=True)
    html = (source / "index.html").read_text(encoding="utf8")
    html = html.replace("<html ", '<html data-preview="true" ').replace("/static/", "./static/")
    (output / "index.html").write_text(html, encoding="utf8")
    (output / "static/index.html").unlink()


if __name__ == "__main__":
    build()
