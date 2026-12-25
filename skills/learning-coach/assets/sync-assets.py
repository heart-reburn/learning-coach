"""Sync a study folder's shared assets from this skill's assets folder.

    python3 sync-assets.py <study-folder>                     # report only: which files differ
    python3 sync-assets.py <study-folder> --apply --keep <dir>  # copy the old files to <dir>, then overwrite them

Run it before building or checking a page. Report mode changes nothing. A study file that matches
no file shipped by the skill may hold local edits: read the diff before applying. Files the skill
no longer ships are listed, never deleted.
"""
import filecmp
import shutil
import sys
from pathlib import Path

SHARED = ["lesson.css", "quiz.js", "lang.js", "check-lesson.js", "cmap.py", "review.py", "bundle.py"]
SKILL = Path(__file__).resolve().parent
TEMPLATES = {"lesson-template.html", "reference-template.html", "task-template.html", "sync-assets.py"}


def main(argv):
    if not argv or argv[0].startswith("-"):
        sys.exit(__doc__)
    dest = Path(argv[0]).expanduser() / "assets"
    apply = "--apply" in argv
    keep = Path(argv[argv.index("--keep") + 1]).expanduser() if "--keep" in argv else None
    if apply and not keep:
        sys.exit("--apply needs --keep <dir> for copies of the old files")
    dest.mkdir(parents=True, exist_ok=True)
    changed = []
    for name in SHARED:
        new, old = SKILL / name, dest / name
        if not old.exists():
            print(f"missing  {name}")
            changed.append(name)
        elif not filecmp.cmp(new, old, shallow=False):
            print(f"differs  {name}")
            changed.append(name)
        else:
            print(f"same     {name}")
    shipped = set(SHARED) | TEMPLATES
    extra = sorted(p.name for p in dest.iterdir() if p.is_file() and p.name not in shipped)
    if extra:
        print("not shipped by the skill (left alone): " + ", ".join(extra))
    if not apply or not changed:
        return
    keep.mkdir(parents=True, exist_ok=True)
    for name in changed:
        if (dest / name).exists():
            shutil.copy2(dest / name, keep / name)
        shutil.copy2(SKILL / name, dest / name)
        print(f"synced   {name}")
    print(f"old copies kept in {keep}")


if __name__ == "__main__":
    main(sys.argv[1:])
