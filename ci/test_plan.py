"""Offline regression tests for the published-release build matrix."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ci import plan


class PlanTests(unittest.TestCase):
    sha = "a" * 40
    versions = ["v0.4.10", "v0.4.11", "v0.5.0", "v0.5.1"]
    fallback = "apelin-0.4.10-instructions-20k.patch"
    original_persona = "apelin-0.4.10-ai-persona.patch"

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        scoped = patch.multiple(plan, ROOT=self.root)
        scoped.start()
        self.addCleanup(scoped.stop)
        git = patch.object(plan, "tag_commit", return_value=self.sha)
        git.start()
        self.addCleanup(git.stop)
        artifacts = patch.object(plan, "has_artifact", return_value=False)
        self.artifacts = artifacts.start()
        self.addCleanup(artifacts.stop)
        self.put(self.fallback)

    def put(self, name, text="fixture"):
        (self.root / name).write_text(text, encoding="utf-8")

    def plan(self, tags=None, *, manual=False, pinned=None, fingerprint="pipeline\nrunner\nxcode"):
        with contextlib.redirect_stdout(io.StringIO()):
            return plan.plan(self.versions if tags is None else tags, pinned or {}, manual, fingerprint)

    def test_selects_a_20k_default_but_never_reuses_an_unreviewed_persona(self):
        self.put(self.original_persona)
        self.put("apelin-0.5.0-instructions-20k.patch")
        self.put("apelin-0.5.0-ai-persona.patch")
        self.put("apelin-0.5.1-instructions-20k.patch")
        jobs, problems = self.plan()
        self.assertEqual(problems, [])
        self.assertEqual([(j["patch"], j["persona_patch"]) for j in jobs], [
            (self.fallback, self.original_persona),
            (self.fallback, ""),
            ("apelin-0.5.0-instructions-20k.patch", "apelin-0.5.0-ai-persona.patch"),
            ("apelin-0.5.1-instructions-20k.patch", ""),
        ])
        self.put("apelin-0.4.11-ai-persona.patch")
        jobs, _ = self.plan(["v0.4.11"])
        self.assertEqual((jobs[0]["patch"], jobs[0]["persona_patch"]),
                         (self.fallback, "apelin-0.4.11-ai-persona.patch"))

    def test_scheduled_dedupe_manual_rebuild_and_digest_changes(self):
        self.put(self.original_persona)
        original, _ = self.plan(["v0.4.10"])
        key = original[0]["artifact"]
        self.artifacts.side_effect = lambda name: name == key
        self.assertEqual(self.plan(["v0.4.10"]), ([], []))
        self.artifacts.reset_mock()
        self.assertEqual(self.plan(["v0.4.10"], manual=True), (original, []))
        self.artifacts.assert_not_called()
        self.put(self.original_persona, "revised persona")
        changed, _ = self.plan(["v0.4.10"])
        self.assertNotEqual(changed[0]["artifact"], key)
        self.assertNotEqual(changed[0]["persona_sha256"], original[0]["persona_sha256"])
        self.assertEqual(changed[0]["patch_sha256"], original[0]["patch_sha256"])
        self.assertNotEqual(self.plan(["v0.4.10"], fingerprint="new runner")[0][0]["artifact"],
                            changed[0]["artifact"])
        self.put(self.fallback, "revised 20k")
        base_changed, _ = self.plan(["v0.4.10"])
        self.assertNotEqual(base_changed[0]["artifact"], changed[0]["artifact"])
        (self.root / self.original_persona).unlink()
        removed, _ = self.plan(["v0.4.10"])
        self.assertNotEqual(removed[0]["artifact"], base_changed[0]["artifact"])
        self.assertEqual(removed[0]["persona_sha256"], "")

    def test_moved_pin_does_not_block_other_tags_or_reuse_artifacts(self):
        jobs, problems = self.plan(self.versions[:2], pinned={"v0.4.10": "b" * 40})
        self.assertEqual([j["tag"] for j in jobs], ["v0.4.11"])
        self.assertEqual(len(problems), 1)
        self.assertIn("pinned commit", problems[0])
        self.artifacts.assert_called_once_with(jobs[0]["artifact"])

    def test_stable_release_filter_is_not_changed_by_optional_patches(self):
        release = {"tag_name": "v0.4.10", "draft": False, "prerelease": False, "published_at": "now"}
        self.assertTrue(plan.published(release))
        for changes in ({"tag_name": "v0.4.9"}, {"tag_name": "v0.4.11-rc.1"},
                        {"draft": True}, {"prerelease": True}, {"published_at": None}):
            self.assertFalse(plan.published({**release, **changes}))


class ArtifactTests(unittest.TestCase):
    def test_only_an_unexpired_artifact_with_the_exact_key_counts(self):
        with patch.dict(plan.os.environ, {"GITHUB_REPOSITORY": "owner/private"}), patch.object(
            plan.subprocess, "check_output"
        ) as gh:
            gh.return_value = '[{"artifacts":[{"name":"a","expired":true},{"name":"a-old","expired":false}]}]'
            self.assertFalse(plan.has_artifact("a"))
            gh.return_value = '[{"artifacts":[]},{"artifacts":[{"name":"a","expired":false}]}]'
            self.assertTrue(plan.has_artifact("a"))
            self.assertIn("name=a", gh.call_args.args[0][-1])


if __name__ == "__main__":
    unittest.main()
