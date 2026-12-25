"""Deploy the ASKAI backend to a Hugging Face Space (Docker).

Prerequisite (the account owner does this once):  hf auth login
  py scripts\deploy_hf.py [--name askai-8086]
Uploads only: Dockerfile, README.md, backend/ (no secrets, no databases).
"""
import argparse
import sys
from pathlib import Path

from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="askai-8086")
    a = ap.parse_args()
    api = HfApi()
    user = api.whoami()["name"]
    repo = f"{user}/{a.name}"
    api.create_repo(repo, repo_type="space", space_sdk="docker", exist_ok=True, private=False)
    api.upload_file(path_or_fileobj=str(ROOT / "deploy/hf_space/Dockerfile"), path_in_repo="Dockerfile",
                    repo_id=repo, repo_type="space")
    api.upload_file(path_or_fileobj=str(ROOT / "deploy/hf_space/README.md"), path_in_repo="README.md",
                    repo_id=repo, repo_type="space")
    api.upload_folder(folder_path=str(ROOT / "backend"), path_in_repo="backend", repo_id=repo,
                      repo_type="space", ignore_patterns=["__pycache__/*", "*.pyc", "*.sqlite3*", "*.env"],
                      commit_message="Deploy ASKAI backend")
    host = f"{user}-{a.name}".lower().replace("_", "-").replace(".", "-")
    print(f"Space:   https://huggingface.co/spaces/{repo}")
    print(f"Secrets: https://huggingface.co/spaces/{repo}/settings")
    print(f"API URL: https://{host}.hf.space")
    return 0


if __name__ == "__main__":
    sys.exit(main())
