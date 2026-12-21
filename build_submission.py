"""Create a source-only submission ZIP after a real video URL has been added."""
import argparse
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
FILES = ["app.py","requirements.txt","README.md","QA_REPORT.md","video_link.txt",
         "smoke.py","start.ps1","build_submission.py",".gitignore"]
DIRS = ["agents","mcp_servers","mcp_config","services","tests"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name",default="Agents_PT1_Timur_Kairbekov.zip")
    args = parser.parse_args()
    if Path(args.name).name != args.name or not args.name.lower().endswith(".zip"):
        parser.error("Use a ZIP filename, without a directory.")
    video = (ROOT/"video_link.txt").read_text(encoding="utf-8-sig").strip()
    try:
        url = urlsplit(video)
        valid = url.scheme == "https" and bool(url.hostname) and not any(c.isspace() for c in video)
    except ValueError:
        valid = False
    if not valid:
        parser.error("Replace video_link.txt with the real public HTTPS video URL first.")
    output = ROOT.parent/args.name
    if output.exists():
        parser.error(f"Archive already exists: {output}. Rename it or choose --name.")
    paths = [ROOT/name for name in FILES]
    for dirname in DIRS:
        paths.extend(p for p in (ROOT/dirname).rglob("*") if p.is_file() and p.suffix in (".py",".json") and "__pycache__" not in p.parts)
    with ZipFile(output,"w",ZIP_DEFLATED) as z:
        for path in sorted(paths):
            z.write(path,path.relative_to(ROOT).as_posix())
    with ZipFile(output) as z:
        if z.testzip() is not None:
            raise RuntimeError("ZIP integrity check failed")
    print(f"Created {output} ({len(paths)} files). Verify the video link in an incognito browser before submission.")


if __name__=="__main__":
    main()
