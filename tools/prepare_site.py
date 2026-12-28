from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[1]
target = root / "site_docs"
for name in ("Navalart_Building_Handbook.md", "Navalart_Livery_Study.md"):
    shutil.copyfile(root / name, target / name)
for path in (target / "docs").rglob("*"):
    if path.is_file():
        shutil.copyfile(root / "docs" / path.relative_to(target / "docs"), path)
