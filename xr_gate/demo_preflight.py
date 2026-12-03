"""촬영 전 점검 (모델 호출 없음, 요금 없음).

실행: .\\.venv\\Scripts\\python.exe demo_preflight.py
- 가상환경·패키지 버전, API 키가 들어 있는지(값은 출력하지 않음), builds.json이 원래 값인지 확인
- 키 없이 도는 시험 4종(test_server · test_rag · test_graph · test_style)을 차례로 실행
"""
import importlib.metadata as md
import json
import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
ok = True


def check(name, passed, detail=""):
    global ok
    ok &= passed
    print(f"  {'✅' if passed else '❌'} {name}" + (f"  ({detail})" if detail else ""))


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
print("XR-Gate 촬영 전 점검\n")
check("Python 3.12", sys.version_info[:2] == (3, 12), sys.version.split()[0])
for pkg, want in [("langgraph", "1.2.15"), ("langchain", "1.4.5"), ("fastmcp", "4.1.0"), ("langchain-google-genai", "4.4.2")]:
    try:
        have = md.version(pkg)
        check(f"{pkg} {want}", have == want, have)
    except md.PackageNotFoundError:
        check(f"{pkg} {want}", False, "설치 안 됨")
env = dotenv_values(ROOT / ".env") if (ROOT / ".env").exists() else {}
check(".env에 GEMINI_API_KEY 있음 (값은 출력하지 않음)", bool(env.get("GEMINI_API_KEY")) and "여기에" not in env.get("GEMINI_API_KEY", ""))
m = json.loads((ROOT / "data" / "builds.json").read_text(encoding="utf-8"))["builds"]["XR-002"]["measurements"]
check("builds.json XR-002가 원래 값(65fps, 15.4ms)", (m["avg_fps"], m["frame_time_ms"]) == (65, 15.4),
      f"지금 {m['avg_fps']}fps, {m['frame_time_ms']}ms")
print("\n키 없이 도는 시험")
for test in ["test_server.py", "test_rag.py", "test_graph.py", "test_style.py"]:
    p = subprocess.run([sys.executable, test], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    last = (p.stdout.strip().splitlines() or [""])[-1]
    check(test, p.returncode == 0, last[:60])
print("\n" + ("모두 통과. 촬영을 시작해도 됩니다." if ok else "❌ 항목을 먼저 해결하세요."))
sys.exit(0 if ok else 1)
