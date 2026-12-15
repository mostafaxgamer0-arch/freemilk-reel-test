from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path.cwd()
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
STAGING_DIR = Path(r"D:\ai-cache\tmp\skills-staging")

REPOS = {
    "kallaway-consultant": "https://github.com/cindyxu1030/kallaway-consultant.git",
    "content-skills": "https://github.com/vyralcontent/content-skills.git",
    "neuro-copy": "https://github.com/parag/neuro-copy.git",
}

CONTENT_SKILLS_ALLOWLIST = [
    "viral-hooks",
    "viral-instagram-reels",
    "viral-captions-and-ctas",
    "viral-short-form",
]

REQUIRED_INSTALLED = [
    "kallaway-consultant",
    "neuro-copy",
    "viral-hooks",
]


def force_rmtree(target: Path) -> None:
    if not target.exists():
        return
    for root, dirs, files in os.walk(target, topdown=False):
        for name in files:
            p = Path(root) / name
            try:
                os.chmod(p, stat.S_IWRITE)
            except OSError:
                pass
        for name in dirs:
            p = Path(root) / name
            try:
                os.chmod(p, stat.S_IWRITE)
            except OSError:
                pass
    shutil.rmtree(target)


def copy_skill_dir(src: Path, dst: Path) -> None:
    if dst.exists():
        force_rmtree(dst)
    shutil.copytree(
        src,
        dst,
        ignore=shutil.ignore_patterns(".git", ".github", "__pycache__", ".DS_Store"),
    )


def clone_repo(name: str, url: str) -> Path:
    dest = STAGING_DIR / name
    if dest.exists():
        force_rmtree(dest)
    cmd = ["git", "clone", "--depth", "1", url, str(dest)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"git clone failed for {url}:\n{proc.stderr}")
    return dest


def find_skill_dirs(repo_dir: Path) -> list[Path]:
    found: list[Path] = []
    for p in repo_dir.rglob("SKILL.md"):
        if ".git" in p.parts:
            continue
        found.append(p.parent)
    return sorted(found, key=lambda d: (len(d.parts), str(d)))


def main() -> int:
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    installed: list[str] = []

    try:
        for repo_name, url in REPOS.items():
            repo_dir = clone_repo(repo_name, url)
            skill_dirs = find_skill_dirs(repo_dir)
            print(f"[DISCOVERED] {repo_name}: {[str(d.relative_to(repo_dir)) for d in skill_dirs]}")

            if repo_name in ("kallaway-consultant", "neuro-copy"):
                if not skill_dirs:
                    raise RuntimeError(f"No SKILL.md found in {repo_name}")
                src_dir = skill_dirs[0]
                dst_dir = SKILLS_DIR / repo_name
                copy_skill_dir(src_dir, dst_dir)
                installed.append(repo_name)
                print(f"[INSTALLED] {repo_name} -> {dst_dir}")

            elif repo_name == "content-skills":
                matched = 0
                for d in skill_dirs:
                    if d.name in CONTENT_SKILLS_ALLOWLIST:
                        dst_dir = SKILLS_DIR / d.name
                        copy_skill_dir(d, dst_dir)
                        installed.append(d.name)
                        matched += 1
                        print(f"[INSTALLED] {d.name} -> {dst_dir}")
                if matched == 0:
                    available = [d.name for d in skill_dirs]
                    raise RuntimeError(
                        f"None of {CONTENT_SKILLS_ALLOWLIST} matched in content-skills. "
                        f"Available skill folders: {available}"
                    )
    finally:
        force_rmtree(STAGING_DIR)
        print(f"[CLEANUP] Removed {STAGING_DIR}")

    missing = [name for name in REQUIRED_INSTALLED if not (SKILLS_DIR / name / "SKILL.md").is_file()]
    print(f"[SUMMARY] Installed: {sorted(set(installed))}")
    if missing:
        print(f"[ERROR] Missing required skills: {missing}", file=sys.stderr)
        return 1
    print("[PASS] All required script-stack skills installed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
