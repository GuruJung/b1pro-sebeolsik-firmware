"""Check draft and asset guards offline. No token, device or actual ZIP is used."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import distribution as dist
import draft_upload as upload


class ManagerTests(unittest.TestCase):
    def test_manager_archives(self):
        self.assertEqual(upload.TAG, "v1.1.0")
        self.assertEqual(upload.ARCHIVES, {target: f"b1fw-1.1.0-{target}.zip"
                                           for target in ("macos-arm64", "macos-amd64", "windows-amd64")})
        self.assertEqual(set(upload.ARCHIVES.values()), dist.TARGETS.keys())

    def test_extracted_cli_checks(self):
        version = "b1fw 1.1.0"
        usage = "관리자 v1.1.0 · 3434:071A\n  b1fw verify 파일\n  b1fw install-dev 파일.b1fw"
        result = "모의 설치·복원 검사 통과"
        with patch.object(dist, "run_cli", side_effect=[version, usage, result]) as run, patch("builtins.print"):
            dist.check_cli("binary")
            self.assertEqual(run.call_args_list, [call("binary", arg) for arg in ("version", "help", "--selftest")])
        for outputs in (("b1fw 1.0.0", usage, result),
                        (version, usage.replace("1.1.0", "1.0.0"), result),
                        (version, usage.replace("install-dev", "install"), result),
                        (version, usage, "failed")):
            with self.subTest(outputs=outputs), patch.object(dist, "run_cli", side_effect=outputs), \
                    self.assertRaises(ValueError):
                dist.check_cli("binary")


class DraftTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.sha = "a" * 40
        self.target = "macos-arm64"
        self.name = upload.ARCHIVES[self.target]
        data = b"synthetic"
        self.digest = sha256(data).hexdigest()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.summary = Path(folder.name) / "summary"
        env = dict(GITHUB_REPOSITORY=upload.REPO, GITHUB_REF="refs/heads/main",
                   GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_SHA=self.sha,
                   TESTED_SHA256=self.digest, GITHUB_STEP_SUMMARY=str(self.summary))
        stack.enter_context(patch.dict(os.environ, env))
        stack.enter_context(patch.object(upload, "Path", lambda path: Path(folder.name) / path))
        self.binary = Path(folder.name) / "build/cli" / self.name
        self.binary.parent.mkdir(parents=True)
        self.binary.write_bytes(data)
        self.draft = dict(id=42, draft=True, prerelease=False, tag_name="v1.1.0",
                          target_commitish=self.sha, assets=[])
        self.asset = dict(id=123, state="uploaded", name=self.name, size=len(data),
                          digest="sha256:" + self.digest)
        self.responses = {"git/ref/heads/main": {"object": {"sha": self.sha}},
                          "git/matching-refs/tags/v1.1.0": [], "releases/42": self.draft}
        self.writes = []
        stack.enter_context(patch.object(upload, "request", self.request))

    def request(self, path, data=None):
        if data is None:
            return self.responses[path]
        self.writes.append((path, data))
        self.draft["assets"].append(self.asset)
        return {"id": 123}

    def stage(self):
        upload.stage(self.sha, "42", self.target, self.sha)

    def test_success_and_no_overwrite(self):
        self.stage()
        self.assertIn(f"{self.digest}  {self.name}", self.summary.read_text())
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertEqual(self.writes, [("releases/42/assets?name=" + self.name, b"synthetic")])

    def test_missing_manager(self):
        self.binary.rename(self.binary.with_name("b1fw-1.0.0-macos-arm64.zip"))
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertFalse(self.writes)

    def test_wrong_draft(self):
        for field, value in (("id", 1), ("draft", False), ("prerelease", True), ("tag_name", "v1.0.0"),
                             ("target_commitish", "main"), ("target_commitish", "b" * 40),
                             ("assets", [{"name": "b1fw-1.0.0-macos-arm64.zip"}])):
            with self.subTest(field=field), patch.dict(self.draft, {field: value}), self.assertRaises(SystemExit):
                self.stage()
        self.assertFalse(self.writes)

    def test_wrong_source_or_existing_tag(self):
        for var in ("GITHUB_SHA", "GITHUB_REF", "GITHUB_REPOSITORY", "GITHUB_EVENT_NAME", "TESTED_SHA256"):
            with self.subTest(var=var), patch.dict(os.environ, {var: "wrong"}), self.assertRaises(SystemExit):
                self.stage()
        with self.assertRaises(SystemExit):
            upload.stage(self.sha, "42/assets", self.target, self.sha)
        with self.assertRaises(SystemExit):
            upload.stage(self.sha, "42", "firmware", self.sha)
        with self.assertRaises(SystemExit):
            upload.stage(self.sha, "42", self.target, "b" * 40)
        with patch.dict(self.responses["git/ref/heads/main"]["object"], sha="changed"), self.assertRaises(SystemExit):
            self.stage()
        self.responses["git/matching-refs/tags/v1.1.0"] = [{"ref": "refs/tags/v1.1.0"}]
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertFalse(self.writes)

    def test_no_retry_for_uncertain_upload(self):
        self.asset["digest"] = "wrong"
        with self.assertRaises(SystemExit):
            self.stage()
        self.assertEqual(len(self.writes), 1)
        self.assertFalse(self.summary.exists())


if __name__ == "__main__":
    unittest.main()
