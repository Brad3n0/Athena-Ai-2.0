import tempfile
import unittest
from pathlib import Path
from athena import tools
from athena.v2_runtime import EchoQueue,GameGuard,Resources
class CapabilityTests(unittest.TestCase):
    def test_independent_switches(self):
        base={"tools_enabled":True,"pc_enabled":True,"files_enabled":True,"screen_enabled":True}
        names=lambda s:{t.name for t in tools.enabled_tools(s)}
        enabled=names(base)
        self.assertIn("queue_studio_document",enabled)
        self.assertIn("run_routine",enabled)
        disabled=names({**base,"studio_enabled":False,"routines_enabled":False})
        self.assertNotIn("queue_studio_document",disabled)
        self.assertNotIn("run_routine",disabled)
        self.assertIn("studio_status",disabled)
        self.assertIn("open_app",disabled)
        self.assertIn("list_folder",disabled)
        self.assertNotIn("look_at_screen",names({**base,"screen_enabled":False}))
    def test_disabled_export_waits_without_blocking_reminder(self):
        with tempfile.TemporaryDirectory() as folder:
            q=EchoQueue(Path(folder)/"queue.db")
            export=q.add({"kind":"studio"},"render",0)
            reminder=q.add({"kind":"reminder"},"light",0)
            job=q.claim(GameGuard(),Resources(),admit=lambda p:p["kind"]!="studio")
            self.assertEqual(job["id"],reminder)
            q.finish(reminder,{"message":"done"})
            self.assertEqual(q.claim(GameGuard(),Resources())["id"],export)
