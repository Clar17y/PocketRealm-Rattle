"""Exercise cleanup and isolation paths without contacting a Docker daemon."""
import os
import unittest
from unittest import mock

from online import sandbox


class IsolationTests(unittest.TestCase):
    @mock.patch.object(sandbox, "_run")
    def test_archive_copied_before_start_and_removed_on_failure(self, run):
        cid = "c" * 64
        run.side_effect = [cid, sandbox.CommandError("copy failed"), cid]
        with self.assertRaisesRegex(sandbox.CommandError, "copy failed"):
            with sandbox.container(("docker",), "runtime", [], [], archive=b"binary"):
                self.fail("Unexpected start")
        copy, remove = run.call_args_list[1:]
        self.assertEqual(copy, mock.call("docker", "cp", "-", cid + ":/tmp", data=b"binary", timeout=90))
        self.assertEqual(remove.args, ("docker", "rm", "--force", "--volumes", cid))

    @mock.patch.dict(os.environ, {"DOCKER_HOST": "tcp://example.invalid:2376"})
    @mock.patch.object(sandbox, "_run")
    def test_custom_host_never_contacted(self, run):
        with self.assertRaisesRegex(RuntimeError, "DOCKER_HOST"):
            sandbox.local_docker()
        run.assert_not_called()

    @mock.patch.dict(os.environ, {}, clear=True)
    @mock.patch.object(sandbox, "_run")
    def test_remote_context_refused(self, run):
        run.side_effect = ["remote", "ssh://example.invalid"]
        with self.assertRaisesRegex(RuntimeError, "local Docker"):
            sandbox.local_docker()
        self.assertEqual(run.call_count, 2)

    @mock.patch.dict(os.environ, {}, clear=True)
    @mock.patch.object(sandbox, "_run")
    def test_local_context_is_pinned(self, run):
        run.side_effect = ["local", "unix:///var/run/docker.sock"]
        self.assertEqual(sandbox.local_docker(), ("docker", "--context", "local"))

    @mock.patch.object(sandbox, "_run")
    def test_failed_start_cleans_up_both_ids(self, run):
        first, second = "1" * 64, "2" * 64
        run.side_effect = [first, first, second, sandbox.CommandError("start failed"), second, first]
        with self.assertRaisesRegex(sandbox.CommandError, "start failed"):
            with sandbox.container(("docker",), sandbox.PG_IMAGE, [], []) as cid:
                with sandbox.container(("docker",), sandbox.REDIS_IMAGE, [], [],
                                       network="container:" + cid):
                    self.fail("Unexpected success")
        calls = [call.args for call in run.call_args_list]
        for create, network in [(calls[0], "none"), (calls[2], "container:" + first)]:
            self.assertEqual(create[create.index("--network") + 1], network)
            self.assertIn("--pull=never", create)
        self.assertEqual(calls[-2:], [("docker", "rm", "--force", "--volumes", cid)
                                      for cid in [second, first]])

    @mock.patch.object(sandbox, "_run")
    def test_create_reply_lost_recovers_only_by_unique_label(self, run):
        cid = "b" * 64
        run.side_effect = [sandbox.CommandError("lost reply"), cid, cid]
        with self.assertRaisesRegex(sandbox.CommandError, "lost reply"):
            with sandbox.container(("docker",), sandbox.REDIS_IMAGE, [], []):
                self.fail("Missing create reply")
        create, lookup, remove = [call.args for call in run.call_args_list]
        label = create[create.index("--label") + 1]
        self.assertEqual(lookup[-1], "label=" + label)
        self.assertEqual(remove, ("docker", "rm", "--force", "--volumes", cid))

    @mock.patch.object(sandbox, "_run")
    def test_never_remove_ambiguous_containers(self, run):
        run.side_effect = ["bad-id", "a" * 64 + "\n" + "b" * 64]
        with self.assertRaisesRegex(sandbox.CommandError, "Ambiguous ownership"):
            with sandbox.container(("docker",), sandbox.PG_IMAGE, [], []):
                self.fail("Unexpected start")
        self.assertEqual(run.call_count, 2)
