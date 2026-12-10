import unittest
from unittest.mock import patch, AsyncMock
from athena import expressive_voice as voice

class ExpressiveTests(unittest.IsolatedAsyncioTestCase):
    def test_payload(self):
        p=voice.payload("Hello","ara",2,"es")
        self.assertEqual(p["voice_id"],"ara")
        self.assertEqual(p["speed"],1.5)
        self.assertEqual(p["language"],"es-MX")
        self.assertEqual(p["output_format"]["codec"],"mp3")
        self.assertEqual(voice.payload("Hello","eve",1,"en")["voice_id"],"eve")
        with self.assertRaises(voice.VoiceError):
            voice.payload("Hello","unknown",1,"en")

    async def test_opt_in_and_offline(self):
        for settings in ({"tts_engine":"auto"},{"tts_engine":"xai","offline_mode":True},{"tts_engine":"xai","web_enabled":False}):
            with patch.object(voice.httpx,"AsyncClient") as client:
                with self.assertRaises(voice.VoiceError):
                    await voice.synthesize("Hello","ara",1,"en",settings)
                client.assert_not_called()

    async def test_missing_key(self):
        with patch.object(voice,"key",return_value=""),patch.object(voice.httpx,"AsyncClient") as client:
            with self.assertRaisesRegex(voice.VoiceError,"API key"):
                await voice.synthesize("Hello","eve",1,"en",{"tts_engine":"xai"})
            client.assert_not_called()

    async def test_official_endpoint_and_audio(self):
        import httpx
        with patch.object(voice,"key",return_value="test-only"),patch.object(voice.httpx,"AsyncClient") as client:
            post=AsyncMock(return_value=httpx.Response(200,content=b"audio",headers={"content-type":"audio/mpeg"}))
            client.return_value.__aenter__.return_value.post=post
            result=await voice.synthesize("Hello","eve",1,"en",{"tts_engine":"xai"})
            self.assertEqual(result,b"audio")
            self.assertEqual(post.call_args.args[0],"https://api.x.ai/v1/tts")
            self.assertEqual(post.call_args.kwargs["json"]["voice_id"],"eve")
            self.assertFalse(client.call_args.kwargs["follow_redirects"])
