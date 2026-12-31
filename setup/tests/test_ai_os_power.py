"""ai-os off / on: stops what runs, stays idempotent, and restores exactly that."""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("ai_os_power", ROOT / "setup" / "ai-os-power.py")
power = importlib.util.module_from_spec(spec)
spec.loader.exec_module(power)


class Machine:
    """A fake Mac: loaded launchd labels, a Docker engine and its running containers."""

    def __init__(self):
        self.loaded = {"ai.os.ollama", "ai.os.health", "extra.redis"}
        self.engine = True
        self.containers = ["falkordb", "postgres"]
        self.calls = []
        self.fail = None

    def run(self, *cmd, timeout=300):
        self.calls.append(" ".join(cmd))
        if self.fail and self.fail in self.calls[-1]:
            return 1, "boom"
        tool, verb = cmd[0], cmd[1]
        if tool == "launchctl":
            label = Path(cmd[-1]).name.removesuffix(".plist")  # a plist path uses backslashes on Windows
            if verb == "print":
                return (0, "") if label in self.loaded else (1, "not found")
            if verb == "bootout":
                self.loaded.discard(label)
            if verb == "bootstrap":
                self.loaded.add(label)
            return 0, ""
        if verb == "ps":
            return (0, "\n".join(self.containers)) if self.engine else (1, "no daemon")
        if verb == "desktop":
            self.engine = cmd[2] == "start"
        if verb == "stop":
            self.containers = []
        if verb == "start":
            self.containers = list(cmd[2:])
        return 0, ""


class PowerTests(unittest.TestCase):
    def setUp(self):
        self.machine = Machine()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "off.json"
        extra = Path(tmp.name) / "off-extra.txt"
        extra.write_text("extra.redis  # not an AI-OS service\n\n", encoding="utf-8")
        for patch in (
            mock.patch.object(power, "run", self.machine.run),
            mock.patch.object(power, "STATE", self.state),
            mock.patch.object(power, "EXTRA", extra),
            mock.patch.object(power, "MAC", True),
            mock.patch.object(power.os, "getuid", lambda: 501, create=True),
            mock.patch.object(power.shutil, "which", lambda _: "docker"),
            mock.patch("builtins.print"),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def test_off_then_on_restores_what_was_running(self):
        self.assertEqual(power.main(["off"]), 0)
        self.assertEqual(self.machine.loaded, {"ai.os.health"})  # scheduled jobs stay
        self.assertFalse(self.machine.engine)
        self.assertIn("launchctl disable gui/501/ai.os.ollama", self.machine.calls)
        self.assertTrue(self.state.exists())

        self.assertEqual(power.main(["off"]), 0)  # twice must not forget what to restore
        self.assertEqual(power.main(["on"]), 0)
        self.assertEqual(self.machine.loaded, {"ai.os.health", "ai.os.ollama", "extra.redis"})
        self.assertTrue(self.machine.engine)
        self.assertEqual(self.machine.containers, ["falkordb", "postgres"])
        self.assertFalse(self.state.exists())

    def test_a_failed_on_keeps_the_state(self):
        power.main(["off"])
        self.machine.fail = "docker start "
        self.assertEqual(power.main(["on"]), 1)
        self.assertTrue(self.state.exists())

    def test_without_a_docker_engine_docker_is_left_alone(self):
        self.machine.engine = False
        power.main(["off"])
        power.main(["on"])
        self.assertFalse([c for c in self.machine.calls if c.startswith("docker desktop")])

    def test_on_when_not_off_does_nothing(self):
        self.assertEqual(power.main(["on"]), 0)
        self.assertEqual(self.machine.calls, [])

class OffAwarenessTests(unittest.TestCase):
    """While off, the scheduled jobs must not report the stopped services as failures."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        (home / ".ai-os").mkdir()
        (home / ".ai-os" / "off.json").write_text("{}", encoding="utf-8")
        for patch in (mock.patch.object(Path, "home", lambda: home), mock.patch("builtins.print")):
            patch.start()
            self.addCleanup(patch.stop)

    def load(self, name):
        s = importlib.util.spec_from_file_location(name.replace("-", "_"), ROOT / "setup" / f"{name}.py")
        module = importlib.util.module_from_spec(s)
        s.loader.exec_module(module)
        return module

    def test_health_skips_the_stopped_services(self):
        health = self.load("ai-os-health")
        with mock.patch("sys.argv", ["health", "--only", "docker,ollama,graphiti"]):
            self.assertEqual(health.main(), 0)

    def test_maintain_does_not_expect_containers(self):
        maintain = self.load("ai-os-maintain")
        self.assertEqual(maintain.check_containers()[0][0], maintain.OK)

    def test_backup_is_skipped(self):
        backup = self.load("ai-os-backup")
        for argv in (["backup"], ["backup", "--verify"]):
            with mock.patch("sys.argv", argv), mock.patch.object(backup, "sh", side_effect=AssertionError("ran")):
                self.assertEqual(backup.main(), 0)


if __name__ == "__main__":
    unittest.main()
