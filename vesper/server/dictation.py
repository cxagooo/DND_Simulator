"""One short utterance in, editable text out. No campaign data or DM thread."""
from contextlib import nullcontext
import base64
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading
import time
import wave

RATE=16000
MAX_BYTES=30*RATE*2

def supports_fp16(runtime):
    try:
        return bool(runtime.get_cuda_device_count() and
                    "float16" in runtime.get_supported_compute_types("cuda"))
    except (RuntimeError,ValueError,OSError):
        return False

def whisper_worker(cpu_only=False):
    # The host can run on a different Python version from the optional ASR wheels.
    os.environ["HF_HUB_OFFLINE"]="1"
    import ctranslate2
    import numpy as np
    from faster_whisper import WhisperModel
    gpu=not cpu_only and supports_fp16(ctranslate2)
    device,precision=("cuda","float16") if gpu else ("cpu","int8")
    # Announce the attempted backend before native libraries can fail to load.
    print(device,flush=True)
    if gpu and sys.platform.startswith("linux"):
        import ctypes
        import sysconfig
        lib=Path(sysconfig.get_path("purelib"))/"nvidia/cublas/lib/libcublas.so.12"
        if lib.is_file():
            ctypes.CDLL(str(lib))
    model=WhisperModel(os.environ.get("VESPER_WHISPER_MODEL","large-v3"),device=device,
                       compute_type=precision,cpu_threads=min(8,os.cpu_count() or 1),local_files_only=True)
    print("Whisper ·",model.model.device.upper(),model.model.compute_type.upper(),file=sys.stderr,flush=True)
    while header:=sys.stdin.buffer.read(4):
        size=struct.unpack("<I",header)[0]
        samples=np.frombuffer(sys.stdin.buffer.read(size),dtype="<i2").astype(np.float32)/32768
        segments,_=model.transcribe(samples,language="zh",beam_size=1,temperature=0,
                                    vad_filter=True,vad_parameters={"min_silence_duration_ms":450},
                                    initial_prompt="以下是简体中文。",condition_on_previous_text=False)
        print(json.dumps("".join(s.text for s in segments)),flush=True)

if __name__=="__main__":
    whisper_worker("--cpu" in sys.argv)
    raise SystemExit

from .primitives import RuleError,require

def codex_text(pcm,agents=None):
    from .agent_context import BASE,read_text
    from .agent_rpc import AgentError,Codex,spec
    buf=io.BytesIO()
    with wave.open(buf,"wb") as w:
        w.setparams((1,2,RATE,0,"NONE","not compressed"))
        w.writeframes(pcm)
    audio=dict(type="audio",url="data:audio/wav;base64,"+base64.b64encode(buf.getvalue()).decode())
    tool=spec("submit_transcript","提交录音转写",{"text":{"type":"string"}},["text"])
    result=[]
    def receive(name,args):
        require(name=="submit_transcript" and isinstance(args.get("text"),str),"请提交听写文本")
        result.append(args["text"])
        return {"saved":True}
    client=Codex(effort="low")
    try:
        with agents.call(client,"dictation","audio") if agents else nullcontext():
            client.open(read_text(BASE/"vesper-dictation"/"SKILL.md"),[tool],temporary=True,
                        base_instructions="你是中文语音听写员。只转写音频，不做任何回复。")
            client.turn("请听写这段录音。",receive,extra=[audio],timeout=45)
    except (AgentError,OSError,subprocess.TimeoutExpired) as exc:
        raise RuleError("Codex 听写失败，请检查登录、额度和模型的音频支持。") from exc
    finally:
        client.close()
    return result[0] if result else ""

class Dictation:
    def __init__(self):
        self.process=None
        self.device=None
        self.lock=threading.Lock()
        self.agents=None

    def close(self):
        proc,self.process=self.process,None
        self.device=None
        if proc:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()

    def _whisper_once(self,pcm,cpu_only,timeout):
        starting=self.process is None or self.process.poll() is not None
        if starting:
            self.close()
            env=Path(__file__).resolve().parents[1]/".tools"/"dictation"
            exe=env/("Scripts/python.exe" if os.name=="nt" else "bin/python")
            cmd=[str(exe) if exe.is_file() else sys.executable,"-I","-u",__file__]
            if cpu_only:
                cmd.append("--cpu")
            self.process=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        proc=self.process
        timer=threading.Timer(timeout,proc.kill)
        timer.start()
        try:
            if starting:
                self.device=proc.stdout.readline().decode("ascii").strip()
                if self.device not in ("cuda","cpu"):
                    raise ValueError("Whisper startup failed")
            proc.stdin.write(struct.pack("<I",len(pcm))+pcm)
            proc.stdin.flush()
            return json.loads(proc.stdout.readline())
        finally:
            timer.cancel()

    def whisper(self,pcm):
        deadline=time.monotonic()+60
        for cpu_only in (False,True):
            try:
                return self._whisper_once(pcm,cpu_only,deadline-time.monotonic())
            except (ValueError,OSError) as exc:
                # A CUDA failure can terminate the native worker during decoding.
                # Retry this recording once in a clean CPU worker, then reuse it.
                retry=self.device=="cuda" and not cpu_only and time.monotonic()<deadline
                self.close()
                if not retry:
                    raise RuleError("Whisper 听写失败，请检查桌主机的语音环境和本地模型。") from exc
                print("Whisper · GPU 不可用，改用 CPU INT8 重试本次听写。",file=sys.stderr,flush=True)

    def transcribe(self,source,pcm):
        require(source in ("whisper","codex"),"未知语音来源")
        require(RATE//2<=len(pcm)<=MAX_BYTES and len(pcm)%2==0,"请录制 0.25 至 30 秒的语音。")
        require(any(abs(x)>64 for x in memoryview(pcm).cast("h")),"没听到声音，请检查麦克风。")
        require(self.lock.acquire(timeout=12 if source=="whisper" else 3),"正在处理另一段语音，请稍后再试。")
        try:
            if source=="whisper":
                text=self.whisper(pcm)
            else:
                text=codex_text(pcm,self.agents) if self.agents else codex_text(pcm)
            text=text.strip()
            require(text,"没有听清，请再说一次。")
            require(len(text)<=1500,"语音超过 1500 字，请分段说。")
            return text
        finally:
            self.lock.release()
