"""Tests for no-heavy-on-mac.py, run the way settings.json runs it: /usr/bin/python3 hooks/no-heavy-on-mac.test.py"""
import json, os, pathlib, subprocess, tempfile, time, unittest

HOOK = pathlib.Path(__file__).resolve().parent / 'no-heavy-on-mac.py'
SAY = next(iter(sorted(pathlib.Path('/Volumes/offload/projects').glob('*/voices/say.py'))), None)     # the script behind this hook
WIRED = '/usr/bin/python3 -I -S {} 2>/dev/null || exit 0'

FILES = {
    'voices/say.py': '"""speak"""\nimport sys, numpy as np\nimport soundfile as sf, mlx.core as mx\nfrom mlx_audio.tts.utils import load\n',
    'voices/late.py': 'import sys\ndef main():\n    import torch\nmain()\n',
    'voices/newer.py': 'match 1:\n    case 1:\n        import numpy; import torch\n',
    'voices/via.py': 'from engine import speak\n',
    'voices/engine.py': 'import faster_whisper\n',
    'voices/starts.py': 'import subprocess, sys\nsubprocess.run([sys.executable, "voices/say.py", "bank"])\n',
    'voices/far.py': 'import subprocess\nsubprocess.run(["ssh", "gpu", "python say.py && blender -b a.blend -a"])\n',
    'voices/all.sh': '#!/bin/bash\ncd "$(dirname "$0")"\nfor e in 1 2; do python say.py bank $e; done\n',
    'voices/speak': '#!/usr/bin/env python3\nimport mlx_whisper\n',
    'voices/reqs.txt': 'numpy\ntorch==2.11\n',
    'voices/run.sh': '#!/bin/bash\n# python say.py with mlx, on the other machine\nexec bash "$(dirname "$0")/../tools/far.sh" card voices python "$@"\n',
    'tools/far.sh': '#!/bin/bash\nset -u; L=gpu; D=$2; shift 2\nS="ssh -o BatchMode=yes"\nX=(--exclude old --exclude \'ep*/in\')\n'
                    '$S $L \'mkdir -p x\' || { echo \'cannot be reached\'; exit 75; }\nrsync -aR "${X[@]}" -e "$S" voices $L:x/\n'
                    'C=$(printf \'%q \' "$@")\n$S $L "bash -s" <<E2\ncd x/$D && $C\npython say.py\nblender -b a.blend -a\nE2\nr=$?; exit $r\n',
    'light/thumb.py': '"""torch and mlx are only words here"""\nfrom PIL import Image\nimport numpy as np\nprint("import torch")\n',
    'light/bell.py': 'import bark\n', 'light/bark.py': 'X = 1\n',      # a local file that shares a model library's name
    'light/menu.sh': 'case "$1" in\n  blender|comfy) echo a;;\n  whisper) echo b;;\nesac\n',
    'light/loop_a.py': 'import loop_b\n', 'light/loop_b.py': 'import loop_a\n',
    'light/loop.sh': 'bash light/loop.sh\n',
    'package.json': '{"scripts": {"voices": "python voices/say.py bank", "test": "node --test"}}',
}

BLOCKED = [
    'python voices/say.py bank 1-1',
    'cd voices && python3 -u say.py bank 1-1 2>&1 | tail -3',
    'cd voices\nfor e in 1 2; do HF_HOME=/x nohup python say.py bank $e & done; wait',
    'P=voices/say.py; PY="uv run --with numpy python"; $PY $P bank',
    'python voices/late.py', 'python voices/newer.py', 'python voices/via.py', 'python voices/starts.py',
    'uv run --with mlx-audio --with soundfile python x.py',
    "uv run --with 'mlx-audio==0.6' --with numpy x.py", 'uv run --with=numpy,torch python x.py',
    'uv run --with-requirements voices/reqs.txt python x.py', 'uv run voices/say.py bank 1-1', 'uvx --from mlx-whisper mlx_whisper a.wav',
    'uvx openai-whisper a.wav', 'python -c "import torch"', "python3 -c 'import sys; from transformers import pipeline'",
    "python3 - <<'E'\nimport numpy\nimport mlx.core as mx\nE", "cat > new.py <<'E'\nimport diffusers\nE\npython new.py",
    'python -m mlx_lm.generate --prompt hi', 'python -m whisper a.wav', 'python < voices/say.py',
    'blender -b scene.blend -a', '/Applications/Blender.app/Contents/MacOS/Blender -b -P x.py', 'caffeinate -i timeout 600 blender -b s.blend -f 1',
    'mlx_whisper a.wav', 'whisper a.wav --model small', 'whisper-cli -m m.bin a.wav', 'ollama run llama3 hi', 'llama-cli -m a.gguf', 'mlx_lm.generate --prompt x',
    'bash voices/all.sh', './voices/all.sh', 'source voices/all.sh', './voices/speak a.wav', 'bash -lc "cd voices && python say.py"', 'bash -c \'python "$@"\' _ voices/say.py',
    'npm run voices', 'echo $(python voices/say.py bank)', 'find . -name "*.wav" -exec whisper {} \\;', 'ls *.wav | xargs -n 1 whisper',
    'orca terminal create --command "python voices/say.py bank" --json', 'tmux new -d "python voices/say.py"',
    'ssh gpu uptime || python voices/say.py bank', 'ssh gpu "python say.py" && whisper a.wav',
    'grep -q HEAVY_ON_MAC_OK=1 x; python voices/say.py', 'echo HEAVY_ON_MAC_OK=1; python voices/say.py', 'HEAVY_ON_MAC_OK=0 python voices/say.py',
]

ALLOWED = [
    'ssh gpu "cd x && python voices/say.py bank 1-1"', "ssh gpu 'blender -b s.blend -a'", 'ssh -o BatchMode=yes gpu ollama run llama3',
    "ssh gpu bash -s <<'E'\nuv run --with mlx-audio python say.py\nblender -b a.blend -a\nE", "ssh gpu 'bash -s' < voices/all.sh", 'H=gpu; S="ssh -o X=1 $H"; $S python -c "import torch"',
    'bash tools/far.sh card voices python say.py bank 1-1', './tools/far.sh card voices python say.py', 'voices/run.sh say.py bank 1-1', 'bash voices/run.sh say.py bank', 'python voices/far.py',
    'ffmpeg -i a.mp4 -c:v libx264 b.mp4', 'ffprobe -v error a.mp4', 'python light/thumb.py', 'uv run --with numpy --with pillow python light/thumb.py',
    "python3 -c 'import json; print(\"import torch\")'", "python3 - <<'E'\nfrom PIL import Image\nE", 'python light/bell.py', 'bash light/menu.sh blender', 'python light/loop_a.py', 'bash light/loop.sh',
    'git commit -m "python voices/say.py needs torch; blender -b too"', "git commit -F - <<'E'\nimport torch\nblender -b x\nE", 'git log --oneline -5', 'gh pr view 3', 'rsync -a voices/ gpu:voices/', 'curl -s https://example.com/torch',
    "orca orchestration send --type status --subject 'x' --body 'python voices/say.py; blender -b'", 'orca terminal create --command "npm test"',
    'cat voices/say.py', 'grep -rn "import torch" .', 'sed -n 1,20p voices/say.py', 'ps aux | grep -i "blender|whisper"', "cat > w.sh <<'E'\nblender -b a.blend\nE",
    'case $x in blender) echo 1;; whisper|piper) echo 2;; esac', 'python missing.py', './missing.sh', 'bash missing.sh', 'python', 'npm test', 'npm run missing',
    'blender --version', 'whisper --help', 'command -v blender', 'which ollama mlx_whisper', 'ollama list', 'uv pip install torch',
    'HEAVY_ON_MAC_OK=1 python voices/say.py bank 1-1', 'cd voices && HEAVY_ON_MAC_OK=1 uv run --with mlx-audio python say.py', 'export HEAVY_ON_MAC_OK=1; blender -b a.blend -a', 'env HEAVY_ON_MAC_OK=1 whisper a.wav',
    '', '"', "'", '$(', '`', '${', 'a <<', '((', 'case x in', 'x=(', ')', '\\', '<', "cat <<'E'\nnever ends", '$' * 300, '(' * 3000, '$(' * 3000,
]


class Hook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.dir = cls.tmp.name
        for name, text in FILES.items():
            p = pathlib.Path(cls.dir, name); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text); p.chmod(0o755)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def send(self, raw, hook=HOOK):
        r = subprocess.run(['/bin/sh', '-c', WIRED.format(hook)], input=raw, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        return json.loads(r.stdout)['hookSpecificOutput'] if r.stdout else None

    def ask(self, command, cwd=None, tool='Bash'):
        return self.send(json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': tool, 'cwd': cwd or self.dir, 'tool_input': {'command': command}}))

    def refused(self, out):
        self.assertIsNotNone(out); self.assertEqual(out['permissionDecision'], 'deny')
        for words in ('Linux machine', 'remote runner', 'off or busy', 'owner has said so in their own words'): self.assertIn(words, out['permissionDecisionReason'])

    def test_blocked(self):
        for c in BLOCKED:
            with self.subTest(c): self.refused(self.ask(c))

    def test_allowed(self):
        for c in ALLOWED:
            with self.subTest(c[:80]): self.assertIsNone(self.ask(c))

    @unittest.skipUnless(SAY, 'the real script is not on this machine')
    def test_the_real_script(self):
        root = str(SAY.parent.parent)
        self.refused(self.ask('python voices/say.py bank 1-1', root))
        self.refused(self.ask(f'cd {root} && uv run --with numpy python voices/say.py bank 1-1', '/'))
        for c in ('bash voices/run.sh say.py bank 1-1', 'bash tools/far.sh card voices python say.py bank 1-1'): self.assertIsNone(self.ask(c, root))

    def test_bad_input_and_a_missing_hook_allow(self):
        for raw in ('', 'not json', '[]', 'null', '{}', '{"tool_name": "Bash"}', '{"tool_name": "Bash", "tool_input": {"command": 5}}', '{"tool_name": "Bash", "tool_input": null}'):
            with self.subTest(raw): self.assertIsNone(self.send(raw))
        self.assertIsNone(self.ask('python voices/say.py', tool='Read'))
        self.assertIsNone(self.send('{}', '/nowhere/hook.py'))

    def test_fast(self):
        raw = "cat > big.txt <<'E'\n" + 'some words here\n' * 20000 + "E\npython light/thumb.py"
        for c in ('git status', 'python voices/say.py bank', raw):
            times = []
            for _ in range(5):
                t = time.time(); self.ask(c); times.append(time.time() - t)
            with self.subTest(c[:30]): self.assertLess(sorted(times)[2], .2)


if __name__ == '__main__': unittest.main()
