import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from athena import files,document_backup

class DocumentBackupTests(unittest.TestCase):
    def test_preview_and_backup(self):
        with tempfile.TemporaryDirectory() as t:
            docs=Path(t)/"Documents";docs.mkdir()
            school=docs/"School";school.mkdir()
            original=school/"notes.txt";original.write_text("hello")
            with patch.object(files,"roots",return_value=[docs]),patch.object(files,"HOME",Path(t)):
                preview=files.preview_organize("Documents/School")
                self.assertTrue(preview["preview_only"])
                self.assertTrue(original.exists())
                result=document_backup.backup("Documents/School")
                self.assertTrue(original.exists())
                with zipfile.ZipFile(result["saved_to"]) as z:self.assertEqual(z.read("notes.txt"),b"hello")
                self.assertEqual(result["documents"],1)
                self.assertTrue(Path(result["saved_to"]).parent.name=="Athena_Backups")
