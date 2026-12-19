"""Check draft and asset guards offline. No token, device or actual ZIP is used."""
from contextlib import ExitStack
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import draft_upload as upload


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
        binary = Path(folder.name) / "build/cli" / self.name
        binary.parent.mkdir(parents=True)
        binary.write_bytes(data)
        self.draft = dict(id=42, draft=True, prerelease=False, tag_name="v1.0.0",
                          target_commitish=self.sha, assets=[])
        self.asset = dict(id=123, state="uploaded", name=self.name, size=len(data),
                          digest="sha256:" + self.digest)
        self.responses = {"git/ref/heads/main": {"object": {"sha": self.sha}},
                          "git/matching-refs/tags/v1.0.0": [], "releases/42": self.draft}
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

    def test_wrong_draft(self):
        for field, value in (("id", 1), ("draft", False), ("prerelease", True), ("tag_name", "other"),
                             ("target_commitish", "main"), ("assets", [{"name": "unknown"}])):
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
        self.responses["git/matching-refs/tags/v1.0.0"] = [{"ref": "refs/tags/v1.0.0"}]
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
