import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, AsyncMock
from athena import research, learning, commands, v2_doc_requests, v2_diagnostics

class StabilityTests(unittest.IsolatedAsyncioTestCase):
    def test_blocked_page_not_evidence(self):
        self.assertFalse(research.readable_page({"title":"Just a moment","content":"Verify you are human. "*40}))
        self.assertTrue(research.readable_page({"title":"Reference","content":"Actual research content. "*20}))
        self.assertEqual(research.unsupported_citations("Supported [1] and unsupported [3].", [{"n":1}]),[3])

    def test_preference_and_privacy(self):
        self.assertEqual(learning.explicit_preference("Actually, my favorite color is blue."),("favorite color","User's favorite color is blue."))
        for text in ["My password is hunter123","I like pizza today","Do you know my favorite color?","Can you help me with this?"]:
            self.assertFalse(learning.worth_checking_for_facts(text))

    async def test_auto_preference_correction(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(learning.store,"MEMORY_FILE",Path(folder)/"memory.json"), patch.object(learning,"_ask",new_callable=AsyncMock) as ask:
            old=learning.store.add_memory("User's favorite color is red.",automatic=True,auto_key="favorite color")
            manual=learning.store.add_memory("Keep manual notes.")
            self.assertEqual(await learning.learn_facts(None,"","model","My favorite color is blue.","",0),["User's favorite color is blue."])
            self.assertEqual(await learning.learn_facts(None,"","model","My favorite color is blue.","",0),[])
            memories=learning.store.list_memories()
            self.assertEqual(len(memories),2)
            self.assertEqual(next(m for m in memories if m["id"]==old["id"])["text"],"User's favorite color is blue.")
            self.assertIn(manual,memories)
            ask.assert_not_awaited()

    def test_research_workflow(self):
        self.assertEqual(v2_doc_requests.research_document("Research Pokémon then make a PowerPoint"),("Pokémon","pptx"))
        self.assertIsNone(v2_doc_requests.research_document("Explain how to make a PowerPoint"))
        self.assertEqual(commands.match("Read what's on my screen")[0][0],"look_at_screen")

    def test_tool_result_and_exports(self):
        self.assertTrue(v2_diagnostics.tool_failure({"exit_code":1}))
        self.assertTrue(v2_diagnostics.tool_failure({"denied":True}))
        self.assertFalse(v2_diagnostics.tool_failure({"exit_code":0}))
        checks=v2_diagnostics.export_checks()
        self.assertEqual(len(checks),4)
        self.assertTrue(all(c["status"]=="pass" for c in checks),checks)
