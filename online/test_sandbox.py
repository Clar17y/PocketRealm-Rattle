"""Exercise cleanup and isolation paths without contacting a Docker daemon."""
import os
import unittest
from unittest import mock

from online import sandbox


class IsolationTests(unittest.TestCase):
    @mock.patch.dict(os.environ, {"DOCKER_HOST": "tcp://example.invalid:2376"})
    @mock.patch.object(sandbox, "_run")
    def test_custom_host_never_contacted(self, run):
        with self.assertRaisesRegex(RuntimeError, "DOCKER_HOST"):
            sandbox.local_docker()
        run.assert_not_called()

    @mock.patch.dict(os.environ, {}, clear=True)
    @mock.patch.object(sandbox, "_run")
    def test_remote_context_refused_before_start(self, run):
        run.side_effect = ["remote", "ssh://example.invalid"]
        with self.assertRaisesRegex(RuntimeError, "local Docker"):
            with sandbox.isolated():
                self.fail("Unexpected container launch")
        self.assertEqual(run.call_count, 2)

    @mock.patch.dict(os.environ, {}, clear=True)
    @mock.patch.object(sandbox, "_run")
    def test_local_context_is_pinned(self, run):
        run.side_effect = ["local", "unix:///var/run/docker.sock"]
        self.assertEqual(sandbox.local_docker(), ("docker", "--context", "local"))

    @mock.patch.object(sandbox, "local_docker", return_value=("docker",))
    @mock.patch.object(sandbox, "_run")
    def test_partial_start_cleans_up_both_ids(self, run, docker):
        pg, redis = "1" * 64, "2" * 64
        run.side_effect = [pg, pg, redis, sandbox.CommandError("start failed"), redis, pg]
        with self.assertRaisesRegex(sandbox.CommandError, "start failed"):
            with sandbox.isolated():
                self.fail("Unexpected success")
        calls = [call.args for call in run.call_args_list]
        for create in [calls[0], calls[2]]:
            self.assertIn("--network=none", create)
            self.assertIn("--pull=never", create)
            self.assertIn("--tmpfs", create)
        self.assertEqual(calls[-2:], [("docker", "rm", "--force", "--volumes", cid)
                                      for cid in [redis, pg]])

    @mock.patch.object(sandbox, "_run")
    def test_create_reply_lost_recovers_only_by_unique_label(self, run):
        cid = "b" * 64
        run.side_effect = [sandbox.CommandError("lost reply"), cid, cid]
        with self.assertRaisesRegex(sandbox.CommandError, "lost reply"):
            with sandbox._container(("docker",), sandbox.REDIS_IMAGE, [], []):
                self.fail("Missing create reply")
        create, lookup, remove = [call.args for call in run.call_args_list]
        label = create[create.index("--label") + 1]
        self.assertEqual(lookup[-1], "label=" + label)
        self.assertEqual(remove, ("docker", "rm", "--force", "--volumes", cid))

    @mock.patch.object(sandbox, "_run")
    def test_never_remove_ambiguous_containers(self, run):
        run.side_effect = ["bad-id", "a" * 64 + "\n" + "b" * 64]
        with self.assertRaisesRegex(sandbox.CommandError, "Ambiguous ownership"):
            with sandbox._container(("docker",), sandbox.PG_IMAGE, [], []):
                self.fail("Unexpected start")
        self.assertEqual(run.call_count, 2)

    @mock.patch.object(sandbox, "_run")
    def test_unpause_on_exception_and_reject_unrelated_target(self, run):
        services = sandbox.Services(("docker",), "one", "two")
        with self.assertRaises(ValueError):
            with services.unavailable("someone-else"):
                self.fail("Paused an unrelated service")
        with self.assertRaises(KeyboardInterrupt):
            with services.unavailable("two"):
                raise KeyboardInterrupt
        self.assertEqual(run.call_args_list, [
            mock.call("docker", "pause", "two"), mock.call("docker", "unpause", "two")
        ])
