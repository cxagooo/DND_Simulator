"""Exercise GPU detection and a worker failure without loading a real model."""
import io
import struct
import unittest
from unittest.mock import Mock,patch
from server.dictation import Dictation,supports_fp16
from server.primitives import RuleError

class Whisper(unittest.TestCase):
    def test_device_requires_cuda_and_fp16(self):
        runtime=Mock()
        runtime.get_cuda_device_count.return_value=0
        self.assertFalse(supports_fp16(runtime))
        runtime.get_cuda_device_count.return_value=1
        runtime.get_supported_compute_types.return_value={"float32"}
        self.assertFalse(supports_fp16(runtime))
        runtime.get_supported_compute_types.return_value={"float16","float32"}
        self.assertTrue(supports_fp16(runtime))
        runtime.get_supported_compute_types.side_effect=RuntimeError("driver unavailable")
        self.assertFalse(supports_fp16(runtime))

    def worker(self,output):
        proc=Mock(stdin=Mock(),stdout=io.BytesIO(output))
        proc.poll.return_value=None
        return proc

    def test_native_crash_replays_audio_once_and_keeps_cpu_worker(self):
        gpu=self.worker(b'cuda\n"first"\n')
        cpu=self.worker(b'cpu\n"second"\n"third"\n')
        service=Dictation()
        self.addCleanup(service.close)
        pcm=b'\x01\x02'*8000
        with patch("server.dictation.subprocess.Popen",side_effect=[gpu,cpu]) as launch:
            self.assertEqual(service.transcribe("whisper",pcm),"first")
            self.assertEqual(service.device,"cuda")
            self.assertEqual(service.transcribe("whisper",pcm),"second")
            self.assertEqual(service.device,"cpu")
            self.assertIn("--cpu",launch.call_args.args[0])
            cpu.stdin.write.assert_called_once_with(struct.pack("<I",len(pcm))+pcm)
            self.assertEqual(service.transcribe("whisper",pcm),"third")
            self.assertEqual(launch.call_count,2)

    def test_cpu_error_does_not_loop_or_upload_to_codex(self):
        service=Dictation()
        with patch("server.dictation.subprocess.Popen",return_value=self.worker(b"cpu\n")) as launch, \
             patch("server.dictation.codex_text") as codex:
            with self.assertRaises(RuleError):
                service.transcribe("whisper",b'\x01\x02'*8000)
            launch.assert_called_once()
            codex.assert_not_called()

