"""Exercise the real build, Git push & receipt handling against a disposable local bare repo."""

import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import queue_art as q
import release


class Publishing(unittest.TestCase):
    def setUp(self):
        identity = patch.dict(
            os.environ,
            {
                "GIT_AUTHOR_NAME": "Studio Test",
                "GIT_AUTHOR_EMAIL": "test@example.org",
                "GIT_COMMITTER_NAME": "Studio Test",
                "GIT_COMMITTER_EMAIL": "test@example.org",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        )
        identity.start()
        self.addCleanup(identity.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        replacements = patch.multiple(q, STORE=self.tmp, QUEUE=self.tmp / "queue")
        replacements.start()
        self.addCleanup(replacements.stop)
        q.QUEUE.mkdir()

    def test_deployment_probe_identifies_our_site(self):
        with patch.object(release, "urlopen") as fetch:
            reply = fetch.return_value.__enter__.return_value
            reply.geturl.return_value = "https://unfoldpaper.com/data/wallpapers.json"
            reply.read.return_value = b"ok"
            self.assertEqual(release.production_get("data/wallpapers.json"), b"ok")
            req = fetch.call_args.args[0]
            self.assertEqual(req.full_url, reply.geturl.return_value)
            self.assertIn("UnfoldPaper-DeploymentCheck", req.get_header("User-agent"))

    def test_only_expected_tree_merges(self):
        b = q.create("silk", "iphone-duo", 36)
        q.decide(b, "publish", q.digest(b / "manifest.json"))
        base = self.tmp / "base"
        base.mkdir()
        for part in ["studio", "scripts", "tests", "public"]:
            shutil.copytree(
                q.ROOT / part, base / part, ignore=shutil.ignore_patterns("__pycache__")
            )
        run = release.run
        run(base, "git", "init", "--quiet", "-b", "main")
        run(base, "git", "add", ".")
        run(base, "git", "commit", "-qm", "initial")
        up = self.tmp / "remote.git"
        run(base, "git", "clone", "--bare", str(base), str(up))
        head = "studio/" + b.name
        proposed = []
        merged = []

        def transport(root, *args):
            if args[0] != "gh":
                return run(root, *args)
            if args[2] == "list":
                return json.dumps(proposed)
            if args[2] == "create":
                proposed.append(
                    {
                        "number": 1,
                        "state": "OPEN",
                        "baseRefName": "main",
                        "headRefName": head,
                        "headRefOid": run(up, "git", "rev-parse", head),
                        "baseRefOid": run(up, "git", "rev-parse", "main"),
                        "isCrossRepository": False,
                        "url": "https://example.org/pr/1",
                    }
                )
                return proposed[0]["url"]
            if args[2] == "view":
                return "MERGED" if "--jq" in args else json.dumps(proposed[0])
            self.assertEqual(args[2], "merge")
            self.assertEqual(
                args[-2:], ("--match-head-commit", proposed[0]["headRefOid"])
            )
            merged.append(args[3])
            if len(merged) == 1:
                raise TimeoutError("offline")
            return ""

        with (
            patch.object(release, "REMOTE", str(up)),
            patch.object(release, "run", side_effect=transport),
        ):
            with self.assertRaises(TimeoutError):
                release.release(True, auto=True)
            self.assertFalse((b / "pr.json").exists())
            sha = proposed[0]["headRefOid"]
            for change in [
                {"baseRefName": "other"},
                {"isCrossRepository": True},
                {"headRefOid": "b" * 40},
                {"state": "CLOSED"},
            ]:
                with self.assertRaises(ValueError):
                    release.merge_reviewed(base, b, {**proposed[0], **change}, sha)
            self.assertEqual(merged, ["1"])
            self.assertEqual(release.release(True, auto=True), proposed[0]["url"])
            self.assertEqual(release.read(b / "pr.json")["state"], "MERGED")
            self.assertEqual(release.release(True, auto=True), "No new approved work")
            self.assertEqual(merged, ["1", "1"])
            # The review cannot turn an unrelated script edit into part of the release.
            run(base, "git", "fetch", str(up), head)
            run(base, "git", "checkout", "-q", "FETCH_HEAD")
            (base / "public/app.js").write_text("changed")
            with self.assertRaisesRegex(ValueError, "Unexpected file"):
                release.git_public(base, b.name)
            (base / "public/app.js").write_bytes(
                (q.ROOT / "public/app.js").read_bytes()
            )

            def local(path):
                return (
                    base
                    / "public"
                    / (path + "index.html" if path.endswith("/") else path)
                ).read_bytes()

            with patch.object(release, "production_get", return_value=b'{"items":[]}'):
                self.assertFalse(release.verify_pending(0))
                self.assertFalse((b / "live.json").exists())
            with patch.object(release, "production_get", side_effect=local):
                self.assertTrue(release.verify_pending(0))
                self.assertEqual(q.status(b), "live")
