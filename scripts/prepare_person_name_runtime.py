"""Prepare the local Docker build context for the frozen Thai name model."""
from argparse import ArgumentParser
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfile

from transformers import AutoTokenizer


ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / ".team/thai-name-training/teacher-pilot-04-openvino-selective-ffn"
TOKENIZER_SOURCE = ROOT / ".venv/thai-teacher-base"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".venv/person-name-model")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(FROZEN.resolve()):
        raise ValueError("Use a staging directory outside the frozen artifact directory")
    output.mkdir(parents=True, exist_ok=True)
    frozen = json.loads((FROZEN / "freeze.json").read_bytes())
    if frozen["status"] != "frozen":
        raise ValueError("Expected the frozen Thai person-name model")
    names = ("teacher-int8.xml", "teacher-int8.bin")
    for name in names:
        with (FROZEN / name).open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != frozen["artifact_files_sha256"][name]:
                raise ValueError(f"Frozen artifact changed: {name}")
    tokenizer = AutoTokenizer.from_pretrained(TOKENIZER_SOURCE, local_files_only=True, use_fast=True)
    tokenizer.backend_tokenizer.save(str(output / "tokenizer.json"))
    for name in names:
        copyfile(FROZEN / name, output / name)
    print(output)


if __name__ == "__main__":
    main()
