"""Tests for the shell version manager. Uses throwaway git repositories, never the network.

    python3 -m unittest discover -s tests -v
"""
import contextlib, importlib.util, io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

HOME = tempfile.mkdtemp(prefix="shellverse-test-")
os.environ["HOME"] = HOME
spec = importlib.util.spec_from_file_location("shell_update", Path(__file__).resolve().parent.parent / "files" / "shell-update.py")
su = importlib.util.module_from_spec(spec)
spec.loader.exec_module(su)
REAL_EMIT = su.emit
su.TTY = False


def sh(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env=env, check=True).stdout.strip()


def commit(repo, name, text, msg):
    (Path(repo) / name).write_text(text)
    sh(repo, "add", "-A")
    sh(repo, "commit", "-qm", msg)
    return sh(repo, "rev-parse", "HEAD")


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=HOME))
        self.origin, self.clone = self.dir / "origin", self.dir / "clone"
        self.origin.mkdir()
        sh(self.origin, "init", "-q", "-b", "main")
        self.c1 = commit(self.origin, "a.txt", "1", "first")
        sh(self.dir, "clone", "-q", str(self.origin), str(self.clone))
        self.c2 = commit(self.origin, "b.txt", "2", "second")
        sh(self.origin, "tag", "v1.0")
        self.c3 = commit(self.origin, "c.txt", "3", "third")
        sh(self.origin, "tag", "-a", "-m", "release", "release-two")   # annotated, not a version number
        self.sid = self.dir.name
        self.cfg = {"name": "T", "path": str(self.clone), "mode": "branch"}
        self.events = []
        su.emit = lambda **kw: self.events.append(kw)   # tests read events instead of stdout
        su.BACKUPS = self.dir / "backups"

    def head(self):
        return sh(self.clone, "rev-parse", "HEAD")

    def last(self, ev):
        return next(e for e in reversed(self.events) if e["event"] == ev)

    def apply(self, **kw):
        return su.apply(self.sid, self.cfg, **kw)


class Resolve(Base):
    def test_valid_commit_short_and_full(self):
        self.assertEqual(su.resolve(str(self.clone), self.cfg, {"kind": "commit", "value": self.c2[:7]})["sha"], self.c2)
        self.assertEqual(su.resolve(str(self.clone), self.cfg, {"kind": "commit", "value": self.c1})["sha"], self.c1)

    def test_invalid_commit(self):
        for bad, title in (("deadbeef", "Commit not found"), ("zzzz", "That is not a commit hash"),
                           ("--help", "That is not a commit hash"), ("ab", "That is not a commit hash")):
            with self.assertRaises(su.StepError) as cm:
                su.resolve(str(self.clone), self.cfg, {"kind": "commit", "value": bad})
            self.assertEqual(su.err_info(cm.exception, str(self.clone))["title"] if cm.exception.title is None else cm.exception.title, title)

    def test_valid_tag_including_non_semver(self):
        self.assertEqual(su.resolve(str(self.clone), self.cfg, {"kind": "tag", "value": "v1.0"})["sha"], self.c2)
        self.assertEqual(su.resolve(str(self.clone), self.cfg, {"kind": "tag", "value": "release-two"})["sha"], self.c3)

    def test_invalid_tag(self):
        for bad in ("v9.9", "--upload-pack=x", "a..b"):
            with self.assertRaises(su.StepError):
                su.resolve(str(self.clone), self.cfg, {"kind": "tag", "value": bad})

    def test_branch(self):
        sh(self.origin, "checkout", "-q", "-b", "dev")
        d = commit(self.origin, "d.txt", "d", "on dev")
        self.assertEqual(su.resolve(str(self.clone), self.cfg, {"kind": "branch", "value": "dev"})["sha"], d)
        with self.assertRaises(su.StepError):
            su.resolve(str(self.clone), self.cfg, {"kind": "branch", "value": "gone"})

    def test_latest_detection(self):
        st = su.check_one(self.sid, self.cfg)
        self.assertTrue(st["ok"])
        self.assertEqual(st["behind"], 2)
        self.assertEqual(st["info"]["short"], self.c1[:7])
        self.assertFalse(st["canRollback"])


class Update(Base):
    def test_update_latest_stays_on_branch_and_marks_known_good(self):
        self.assertTrue(self.apply())
        self.assertEqual(self.head(), self.c3)
        self.assertEqual(su.cur_branch(str(self.clone)), "main")
        self.assertEqual(su.vload(self.sid)["known_good"], self.c3)
        self.assertEqual(self.last("done")["message"].split()[0], "Updated")

    def test_update_to_commit_then_latest_returns_to_branch(self):
        self.assertTrue(self.apply(spec={"kind": "commit", "value": self.c2[:8]}))
        self.assertEqual(self.head(), self.c2)
        self.assertEqual(su.cur_branch(str(self.clone)), "")           # detached, exactly that commit
        self.assertTrue(self.apply())
        self.assertEqual((self.head(), su.cur_branch(str(self.clone))), (self.c3, "main"))

    def test_update_to_tag(self):
        self.assertTrue(self.apply(spec={"kind": "tag", "value": "v1.0"}))
        self.assertEqual(self.head(), self.c2)

    def test_update_to_branch(self):
        sh(self.origin, "checkout", "-q", "-b", "dev")
        d = commit(self.origin, "d.txt", "d", "on dev")
        self.assertTrue(self.apply(spec={"kind": "branch", "value": "dev"}))
        self.assertEqual((self.head(), su.cur_branch(str(self.clone))), (d, "dev"))

    def test_same_revision_is_a_no_op(self):
        self.assertTrue(self.apply(spec={"kind": "commit", "value": self.c1}))
        self.assertEqual(self.last("done")["message"][:10], "Already on")
        self.assertEqual(su.vload(self.sid)["events"], [])

    def test_build_runs_and_success_is_recorded(self):
        self.cfg["post"] = [{"cmd": "touch built.txt"}]
        self.assertTrue(self.apply())
        self.assertTrue((self.clone / "built.txt").exists())


class Rollback(Base):
    def test_rollback_walks_back_one_step_at_a_time(self):
        self.apply(spec={"kind": "commit", "value": self.c2})
        self.apply()                                                    # c1 -> c2 -> c3
        self.assertEqual(su.previous_rev(self.sid, str(self.clone)), self.c2)
        self.assertTrue(self.apply(spec={"kind": "commit", "value": su.previous_rev(self.sid, str(self.clone))}, op="rollback"))
        self.assertEqual(self.head(), self.c2)
        self.assertTrue(self.apply(spec={"kind": "commit", "value": su.previous_rev(self.sid, str(self.clone))}, op="rollback"))
        self.assertEqual(self.head(), self.c1)
        self.assertEqual(su.previous_rev(self.sid, str(self.clone)), "")      # nothing further back

    def test_rollback_to_any_recorded_revision(self):
        self.apply(spec={"kind": "commit", "value": self.c2})
        self.apply()
        self.assertTrue(self.apply(spec={"kind": "commit", "value": self.c1}, op="rollback"))
        self.assertEqual(self.head(), self.c1)
        h = su.history(self.sid, self.cfg)
        self.assertEqual([r["sha"] for r in h["revisions"]][0], self.c1)
        self.assertEqual({r["sha"] for r in h["revisions"]}, {self.c1, self.c2, self.c3})

    def test_history_flags(self):
        self.apply()
        h = su.history(self.sid, self.cfg)
        cur = next(r for r in h["revisions"] if r["current"])
        self.assertTrue(cur["knownGood"])
        self.assertEqual(h["previous"], self.c1)
        self.assertEqual(h["events"][0]["status"], "success")


class Safety(Base):
    def test_dirty_tree_blocks_then_stash_keeps_the_edit(self):
        (self.clone / "a.txt").write_text("my edit")
        self.assertTrue(su.dirty_lines(str(self.clone)))
        self.assertFalse(self.apply())
        e = self.last("error")
        self.assertTrue(e["canStash"])
        self.assertEqual((self.head(), (self.clone / "a.txt").read_text()), (self.c1, "my edit"))
        self.assertTrue(self.apply(stash=True))
        self.assertEqual((self.head(), (self.clone / "a.txt").read_text()), (self.c3, "my edit"))
        self.assertTrue(list((self.dir / "backups").glob("*.patch")))      # a copy was saved before stashing

    def test_fetch_failure_changes_nothing(self):
        sh(self.clone, "remote", "set-url", "origin", str(self.dir / "missing"))
        self.assertFalse(self.apply())
        self.assertEqual(self.head(), self.c1)
        self.assertIn("not found", self.last("error")["title"])
        self.assertFalse(su.check_one(self.sid, self.cfg)["ok"])
        self.assertEqual(su.check_one(self.sid, self.cfg, online=False)["info"]["short"], self.c1[:7])   # viewing works offline

    def test_commit_already_in_the_clone_works_offline(self):
        sh(self.clone, "remote", "set-url", "origin", str(self.dir / "missing"))
        self.assertTrue(self.apply(spec={"kind": "commit", "value": self.c1[:6]}))

    def test_checkout_failure_keeps_the_old_revision_and_the_file(self):
        (self.clone / "b.txt").write_text("untracked, in the way")
        self.assertFalse(self.apply(spec={"kind": "commit", "value": self.c2}))
        self.assertEqual((self.head(), (self.clone / "b.txt").read_text()), (self.c1, "untracked, in the way"))
        self.assertEqual(self.last("error")["title"], "A file in the way blocks the checkout")

    def test_build_failure_restores_and_keeps_known_good(self):
        self.assertTrue(self.apply(spec={"kind": "commit", "value": self.c2}))     # known good = c2
        self.cfg["post"] = [{"cmd": "echo boom >&2; false"}]
        self.assertFalse(self.apply())
        e = self.last("error")
        self.assertTrue(e["rolledBack"])
        self.assertEqual((self.head(), su.vload(self.sid)["known_good"], e["knownGood"]), (self.c2, self.c2, self.c2[:7]))
        failed = su.vload(self.sid)["events"][-1]
        self.assertEqual((failed["status"], failed["to"]), ("rolled_back", self.c3))
        self.assertIn(self.c3[:7], su.git(str(self.clone), "log", "--format=%h", "-n1", self.c3))   # the failed revision still exists

    def test_keep_failed_leaves_the_target_for_inspection(self):
        self.cfg["post"] = [{"cmd": "false"}]
        self.assertFalse(self.apply(keep=True))
        self.assertEqual(self.head(), self.c3)
        self.assertTrue(self.last("error")["kept"])

    def test_health_check_failure_restores(self):
        self.cfg["health"] = {"files": ["c.txt", "never-there.qml"]}
        self.assertFalse(self.apply())
        self.assertEqual(self.head(), self.c1)
        self.assertIn("Health check", self.last("error")["title"])


class Reading(Base):
    def test_preview(self):
        p = su.preview(self.sid, self.cfg, {"kind": "commit", "value": self.c3})
        self.assertEqual((p["relation"], p["added"], p["removed"], p["files"]), ("upgrade", 2, 0, 2))
        self.assertEqual([c["subject"] for c in p["commits"]], ["third", "second"])
        d = su.preview(self.sid, self.cfg, {"kind": "commit", "value": self.c1})
        self.assertTrue(d["same"])

    def test_preview_downgrade_and_dirty(self):
        self.apply()
        (self.clone / "a.txt").write_text("x")
        p = su.preview(self.sid, self.cfg, {"kind": "tag", "value": "v1.0"})
        self.assertEqual((p["relation"], p["removed"]), ("downgrade", 1))
        self.assertEqual(len(p["dirty"]), 1)

    def test_versions_lists(self):
        t = su.versions(self.sid, self.cfg, "tags", refresh=True)["items"]   # tags arrive with a fetch
        self.assertEqual({i["name"] for i in t}, {"v1.0", "release-two"})
        c = su.versions(self.sid, self.cfg, "commits", flt="second")["items"]
        self.assertEqual([i["subject"] for i in c], ["second"])
        self.assertTrue(any(i["installed"] for i in su.versions(self.sid, self.cfg, "commits")["items"] if i["sha"] == self.c1[:7]))
        b = su.versions(self.sid, self.cfg, "branches")["items"]
        self.assertEqual([i["name"] for i in b], ["main"])

    def test_log_file_records_the_operation(self):
        su.emit = REAL_EMIT
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            su.apply(self.sid, self.cfg)
        text = su.read_log(self.sid)["text"]
        self.assertIn("started", text)
        self.assertIn("Activated", text)

    def test_legacy_history_is_still_understood(self):
        su.HIST.parent.mkdir(parents=True, exist_ok=True)
        su.HIST.write_text(json.dumps({self.sid: {"prev": self.c1, "from": "old", "at": 1}}))
        self.assertEqual(su.undo_stack(su.vload(self.sid)), [self.c1])


if __name__ == "__main__":
    unittest.main()
