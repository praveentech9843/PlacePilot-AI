"""Local operator runner. No HTTP entry point. Each case gets a fresh container."""
import json
import os
import subprocess
import threading
import time
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from app.database import API_DIR, PILOT_DIR

IMAGE = "python@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"
PROOF = (PILOT_DIR if os.environ.get("PLACEPILOT_PILOT") == "1" else
         API_DIR.parents[1] / ".private" / "4b") / "runner.json"
OUTPUT_LIMIT = 65536
WALL_SECONDS = 6
MEMORY = 64 * 1024 * 1024
LABEL = "placepilot.runner=4b"
# Only the bootstrap appears in the container configuration. Input arrives over stdin.
BOOTSTRAP = """
import sys
stream = sys.stdin.buffer
size = int.from_bytes(stream.read(4), 'big')
source = stream.read(size)
try:
    program = compile(source, '<submission>', 'exec')
except SyntaxError:
    sys.exit(65)
exec(program, {'__name__': '__main__'})
"""


@dataclass(frozen=True)
class Result:
    status: str
    output: bytes = field(default=b"", repr=False)


FAILURE = Result("infrastructure_failure")


def docker(*args: str) -> bytes:
    # Docker Desktop can take longer to respond to engine metadata requests after waking.
    timeout = 30 if args[0] in ("info", "image") else 12
    return subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True,
                          check=True, timeout=timeout).stdout


def environment() -> dict:
    engine = json.loads(docker("info", "--format", "{{json .}}"))
    if engine["OSType"] != "linux" or not any("seccomp" in s for s in engine["SecurityOptions"]):
        raise ValueError("Linux with seccomp required")
    image = json.loads(docker("image", "inspect", IMAGE))[0]
    return {"engine": engine["ID"], "version": engine["ServerVersion"], "image": image["Id"],
            "runner": sha256(Path(__file__).read_bytes()).hexdigest()}


def verified() -> bool:
    try:
        return json.loads(PROOF.read_text(encoding="utf8")) == environment()
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return False


def recorded_verification() -> bool:
    """Display the last local result without giving the web process access to Docker."""
    try:
        proof = json.loads(PROOF.read_text(encoding="utf8"))
        return (proof["runner"] == sha256(Path(__file__).read_bytes()).hexdigest()
                and proof["image"] == IMAGE.split("@")[1] and bool(proof["engine"] and proof["version"]))
    except (OSError, ValueError, TypeError, KeyError):
        return False


def create(name: str):
    docker("create", "--pull=never", "--name", name, "--label", LABEL, "--interactive",
           "--network=none", "--ipc=none", "--user=65534:65534", "--read-only", "--init",
           "--cap-drop=ALL", "--security-opt=no-new-privileges", "--log-driver=none",
           "--cpus=0.5", "--memory=64m", "--memory-swap=64m", "--pids-limit=8",
           "--ulimit=cpu=1:2", "--ulimit=nofile=32:32", "--ulimit=core=0:0",
           "--entrypoint=/usr/local/bin/python", IMAGE, "-I", "-B", "-S", "-c", BOOTSTRAP)
    info = json.loads(docker("inspect", "--type=container", name))[0]
    host = info["HostConfig"]
    config = info["Config"]
    limits = {u["Name"]: (u["Soft"], u["Hard"]) for u in host["Ulimits"]}
    if not (config["User"] == "65534:65534" and host["NetworkMode"] == "none"
            and host["IpcMode"] == "none" and host["ReadonlyRootfs"] and host["Init"] and not host["Privileged"]
            and not info["Mounts"] and not host["Binds"] and not host["CapAdd"]
            and host["CapDrop"] == ["ALL"] and "no-new-privileges" in host["SecurityOpt"]
            and host["LogConfig"]["Type"] == "none" and host["PidsLimit"] == 8
            and host["Memory"] == host["MemorySwap"] == MEMORY and host["NanoCpus"] == 500000000
            and limits["cpu"] == (1, 2) and limits["core"] == (0, 0)
            and not host["PortBindings"] and not host["Devices"] and not host["DeviceRequests"]
            and not host["VolumesFrom"] and not host["PidMode"] and not host["ExtraHosts"]
            and not any(key.startswith(("PLACEPILOT_", "PG", "DATABASE_")) for key in config["Env"])):
        raise ValueError("Container isolation check failed")


def attach(name: str, payload: bytes) -> Result:
    output = bytearray()
    exceeded = threading.Event()
    proc = subprocess.Popen(["docker", "start", "-ai", name], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    lock = threading.Lock()
    consumed = 0

    def send():
        try:
            with proc.stdin:
                proc.stdin.write(payload)
        except OSError:
            pass

    def receive(stream):
        nonlocal consumed
        with stream:
            while chunk := stream.read1(4096):
                with lock:
                    consumed += len(chunk)
                    if consumed > OUTPUT_LIMIT:
                        exceeded.set()
                        return
                    if stream is proc.stdout:
                        output.extend(chunk)

    readers = [threading.Thread(target=receive, args=(stream,), daemon=True)
               for stream in (proc.stdout, proc.stderr)]
    writer = threading.Thread(target=send, daemon=True)
    for reader in readers:
        reader.start()
    writer.start()
    deadline = time.monotonic() + WALL_SECONDS
    try:
        while proc.poll() is None:
            if exceeded.wait(0.02):
                return Result("runtime_error")
            if time.monotonic() >= deadline:
                state = json.loads(docker("inspect", "--format", "{{json .State}}", name))
                if state["Running"]:
                    return Result("time_limit_exceeded")
                if state["Status"] != "exited":
                    return FAILURE
                proc.wait(timeout=1)
                break
        for reader in readers:
            reader.join(timeout=1)
            if reader.is_alive():
                return FAILURE
        if exceeded.is_set():
            return Result("runtime_error")
        state = json.loads(docker("inspect", "--format", "{{json .State}}", name))
        if state["Status"] != "exited" or state["Error"] or state["StartedAt"].startswith("0001-"):
            return FAILURE
        if state["OOMKilled"]:
            return Result("memory_limit_exceeded")
        code = state["ExitCode"]
        if code == 0 and proc.returncode == 0:
            return Result("completed", bytes(output))
        if code == 0:
            return FAILURE
        return Result({65: "syntax_error", 152: "time_limit_exceeded"}.get(code, "runtime_error"))
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait(timeout=2)


def _case(source: str, stdin: str) -> Result:
    code = source.encode()
    data = stdin.encode()
    if len(code) > 65536 or len(data) > 1048576:
        return FAILURE
    name = "placepilot-case-" + uuid4().hex
    result = FAILURE
    try:
        create(name)
        result = attach(name, len(code).to_bytes(4, "big") + code + data)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, IndexError):
        result = FAILURE
    finally:
        try:
            docker("rm", "-f", name)
        except (OSError, subprocess.SubprocessError):
            result = FAILURE
    return result


def run_case(source: str, stdin: str) -> Result:
    if not verified():
        return FAILURE
    return _case(source, stdin)


def verify():
    """Only fixed, trusted self-tests may run before the local runner is verified."""
    if PROOF.exists():
        PROOF.unlink()
    current = environment()
    probe = """
import os, socket
assert os.getuid() == os.getgid() == 65534
assert set(os.listdir('/sys/class/net')) == {'lo'}
assert not os.path.exists('/var/run/docker.sock')
assert not any('PASSWORD' in k or 'PLACEPILOT' in k or 'TOKEN' in k for k in os.environ)
assert 'CapEff:\\t0000000000000000' in open('/proc/self/status').read()
assert 'NoNewPrivs:\\t1' in open('/proc/self/status').read()
assert 'Seccomp:\\t2' in open('/proc/self/status').read()
try:
    open('/tmp/check','w')
except OSError:
    pass
else:
    raise AssertionError()
try:
    socket.create_connection(('192.0.2.1', 80), timeout=0.1)
except OSError:
    pass
else:
    raise AssertionError()
print('isolated')
"""
    checks = [
        ("isolation", probe, "completed", b"isolated\n"),
        ("stdin", "import sys; print('diagnostic',file=sys.stderr); print(input())", "completed", b"ok\n"),
        ("separation", "import os; assert not os.path.exists('/tmp/check'); print(input())", "completed", b"ok\n"),
        ("syntax", "if", "syntax_error", b""),
        ("runtime", "raise ValueError()", "runtime_error", b""),
        ("output", "print('x'*1000000)", "runtime_error", b""),
        ("wall", "import time; time.sleep(60)", "time_limit_exceeded", b""),
        ("memory", "a=bytearray(128*1024*1024)", "memory_limit_exceeded", b""),
        ("process", "import os\nfor _ in range(12):\n if os.fork()==0: os._exit(0)", "runtime_error", b""),
        ("cpu", "while True: pass", "time_limit_exceeded", b""),
    ]
    for label, source, status, output in checks:
        result = _case(source, "ok\n")
        print(label, result.status, flush=True)
        if result != Result(status, output):
            raise SystemExit("Verification failed. Runner disabled.")
    if docker("ps", "-aq", "--filter", "label=" + LABEL).strip() or current != environment():
        raise SystemExit("Runner cleanup or environment verification failed")
    PROOF.parent.mkdir(parents=True, exist_ok=True)
    PROOF.write_text(json.dumps(current), encoding="utf8")
    print("Local isolation verified")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["verify"]:
        raise SystemExit("Use python -m app.runner verify")
    verify()
