import unittest
from athena.v2_policy import process_protection, idle_seconds, recall, resource_mode

class PolicyTests(unittest.TestCase):
    def test_processes(self):
        self.assertEqual(process_protection(["Game.exe","Discord.exe"],["game"],True),(True,True))
        self.assertEqual(process_protection(["Discord.exe"],[],False),(False,False))
    def test_idle(self):
        self.assertEqual(idle_seconds(None,True,"balanced"),5)
        self.assertEqual(idle_seconds(2,True,"auto"),2)
        self.assertEqual(idle_seconds(1800,False,"auto"),1800)
        self.assertEqual(idle_seconds(900,True,"auto"),5)
        self.assertEqual(idle_seconds(None,False,"auto",tray_standby=True),30)
        self.assertEqual(idle_seconds(None,True,"auto",tray_standby=True),5)
        self.assertEqual(idle_seconds(1800,False,"balanced"),1800)
    def test_recall(self):
        items=[{"text":"GPU Radeon memory"}]+[{"text":f"Unrelated item {i}"} for i in range(40)]
        out=recall(items,"Radeon GPU",20)
        self.assertEqual(out,[items[0]])
        self.assertEqual(recall(items,"unmatched query"),[])
    def test_mode(self):
        self.assertEqual(resource_mode({"custom_v2_mode":[]}),"auto")
        self.assertEqual(resource_mode({"custom_v2_mode":"idle"}),"idle")
        self.assertEqual(idle_seconds(1800,False,"idle"),30)
        self.assertEqual(idle_seconds(None,False,"idle"),30)
        self.assertEqual(idle_seconds(2,False,"idle"),2)
        self.assertEqual(idle_seconds(None,True,"idle"),5)
