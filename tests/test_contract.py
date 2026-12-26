from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_public_release", ROOT / "scripts/check_public_release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class PublicContractTests(unittest.TestCase):
    def run_command(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, *args],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_public_release_contract(self) -> None:
        result = self.run_command("scripts/check_public_release.py")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_release_scan_prunes_only_git_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in [
                ".git/objects/ignored.md", "nested/.git/ignored.json",
                ".github/ci.yml", "nested/notes.MD", "image.png",
            ]:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            with patch("os.scandir", wraps=os.scandir) as scan:
                files = release.release_text_files(root)
            self.assertEqual(files, [root / ".github/ci.yml", root / "nested/notes.MD"])
            for call in scan.call_args_list:
                self.assertNotIn(".git", Path(call.args[0]).relative_to(root).parts)

    def test_all_jsonl_rows_parse(self) -> None:
        for path in release.release_text_files(ROOT):
            if path.suffix != ".jsonl":
                continue
            for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if line.strip():
                    with self.subTest(path=path.name, line=line_number):
                        self.assertIsInstance(json.loads(line), dict)

    def test_planning_only_manifest_passes_planning_gate(self) -> None:
        result = self.run_command(
            "scripts/validate_deck.py",
            "--manifest",
            "examples/planning_only_manifest.jsonl",
            "--sources",
            "examples/source_ledger.json",
            "--style-contract",
            "examples/style_contract.md",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_planning_only_manifest_fails_full_completion_gate(self) -> None:
        result = self.run_command(
            "scripts/validate_deck.py",
            "--manifest",
            "examples/planning_only_manifest.jsonl",
            "--sources",
            "examples/source_ledger.json",
            "--style-contract",
            "examples/style_contract.md",
            "--research-brief",
            "examples/research_brief.md",
            "--require-complete",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("planning-only route cannot pass", result.stdout)

    def test_command_help(self) -> None:
        for script in (
            "scripts/validate_deck.py",
            "scripts/build_contact_sheet.py",
            "scripts/assemble_pdf.py",
        ):
            with self.subTest(script=script):
                result = self.run_command(script, "--help")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
