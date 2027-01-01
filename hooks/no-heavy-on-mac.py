"""PreToolUse hook (Claude Code and Codex): refuse Bash commands that would run heavy work on this Mac.

Heavy = local speech, language, image and video models, and Blender. The command line often doesn't name them
(`python voices/say.py`), so this also reads the scripts a command runs. ssh and other programs it doesn't know pass.
A failure must never block, so any error or a slow read allows the command. Wire it with `|| exit 0`: python exits 2,
which means "block", when this file is missing. Tests: hooks/no-heavy-on-mac.test.py
"""
import ast, json, os, re, signal, sys

OK = 'HEAVY_ON_MAC_OK'
MODULES = set('''mlx mlx_audio mlx_audio_plus mlx_whisper mlx_lm mlx_vlm mlx_embeddings mflux parakeet_mlx lightning_whisper_mlx
torch torchaudio torchvision transformers diffusers accelerate sentence_transformers ctranslate2 tensorflow vllm llama_cpp ollama
whisper faster_whisper whisperx whisper_timestamped stable_whisper pywhispercpp nemo speechbrain pyannote funasr
TTS kokoro kokoro_onnx kokoro_mlx qwen_tts chatterbox f5_tts f5_tts_mlx bark piper styletts2 outetts parler_tts cosyvoice fish_speech
comfy comfyui bpy'''.split())
# Names a package installs under, where they differ from the module.
PACKAGES = {m.lower() for m in MODULES} | {'openai_whisper', 'coqui_tts', 'chatterbox_tts', 'piper_tts', 'nemo_toolkit',
                                           'pyannote_audio', 'llama_cpp_python', 'fish_audio_sdk', 'suno_bark'}
PROGRAMS = re.compile(r'''(blender([-.]?\d[\d.]*)?|llama-(cli|server|run|bench|batched|mtmd-cli|tts|simple|perplexity)|llamafile|sd-cli
|whisper(-(cli|cpp|server|ctranslate2|stream))?|whisperx|mlx_(whisper|lm|audio|vlm)(\..+)?|mlx\.launch|mflux-.+|insanely-fast-whisper
|comfy|comfyui|tts|tts-server|piper|kokoro(-tts)?|f5-tts_.+|torchrun|accelerate|vllm)$''', re.X | re.I)
HARMLESS = {'--help', '-h', '--version', '-v', '-V'}
SHELLS = {'sh', 'bash', 'zsh', 'dash', 'ksh'}
PYTHON = re.compile(r'(python|pythonw|pypy)[\d.]*t?$', re.I)
# Programs that only run the command after them, and which of their options take a value.
WRAPPERS = {'nohup': '', 'time': '-f -o', 'nice': '-n', 'caffeinate': '-t -w', 'timeout': '-s -k --signal --kill-after',
            'gtimeout': '-s -k --signal --kill-after', 'exec': '-a', 'builtin': '', 'stdbuf': '-i -o -e', 'gstdbuf': '-i -o -e',
            'sudo': '-u -g', 'arch': '', 'setsid': '', 'noglob': '', 'command': '', 'env': '-u -C -S --unset --chdir', 'nocorrect': '',
            'taskpolicy': '-c -d -g -t -l', 'xargs': '-n -P -I -L -s -E -J -R -d -a', 'parallel': '-j', 'unbuffer': '', '-': ''}
UV_VALUES = set('''--with --with-requirements --with-editable -w --python -p --project --directory --extra --group --only-group --no-group
--env-file --index --default-index --index-url -i --extra-index-url --find-links -f --cache-dir --config-file --refresh-package --from
--upgrade-package -P --reinstall-package --package --link-mode --exclude-newer --color --resolution --prerelease -c --constraints
--overrides --python-platform --no-build-package --no-binary-package --allow-insecure-host --no-extra --config-setting -C'''.split())
KEYWORDS = {'do', 'then', 'else', 'elif', 'if', 'while', 'until', '!', '{', '}', 'time', 'done', 'fi', 'esac', 'coproc'}
SPLIT = '\0'   # where an unquoted $VARIABLE breaks into words
MAX_BYTES, MAX_FILES, MAX_DEPTH = 400_000, 40, 4


class Cmd:
    __slots__ = ('words', 'stdin', 'infile', 'outfile', 'ok', 'scope')

    def __init__(self, scope=''):
        self.words, self.stdin, self.infile, self.outfile, self.ok, self.scope = [], None, None, None, False, scope


class Shell:
    """Just enough shell to list the commands a text runs, in order, with simple variables filled in."""

    def __init__(self, text, env, here=None):
        self.s, self.env, self.here, self.i, self.out = text, env, here, 0, []

    def parse(self, end=None):
        s, n = self.s, len(self.s)
        cmd, docs, cases, depth = Cmd(), [], [], 0

        def finish():
            nonlocal cmd
            w = cmd.words
            while w and w[0] in KEYWORDS: w.pop(0)
            if w[:1] in (['for'], ['select']) and len(w) > 3 and w[2] == 'in': self.env[w[1]] = w[3]; w = []
            if w and w[0] == 'case': w = []
            if w and w[0] in ('export', 'declare', 'local', 'typeset', 'readonly'):
                for x in w[1:]: self.assign(x)
                w = []
            k = 0
            while k < len(w) and re.match(r'\w+\+?=', w[k]): k += 1
            for x in w[:k]:
                if x.startswith(OK + '='): cmd.ok = x not in (OK + '=', OK + '=0')
                if k == len(w): self.assign(x)
            cmd.words = w[k:]
            if cmd.words or cmd.outfile or cmd.infile: self.out.append(cmd)
            cmd = Cmd()

        while self.i < n:
            c = s[self.i]
            if cases and cases[-1]:                       # a `case` pattern: skip to its `)`
                m = re.compile(r'\s*(#[^\n]*\n\s*)*').match(s, self.i); self.i = m.end()
                if re.compile(r'esac\b').match(s, self.i): cases.pop(); self.i += 4; continue
                e = s.find(')', self.i)
                if e < 0: self.i = n; break
                self.i = e + 1; cases[-1] = False; continue
            if c in ' \t\r': self.i += 1; continue
            if s.startswith('\\\n', self.i): self.i += 2; continue
            if c == '#':
                e = s.find('\n', self.i); self.i = n if e < 0 else e; continue
            if c == '\n':
                finish(); self.i += 1
                for d, tag, dash in docs: d.stdin = self.heredoc(tag, dash)
                docs = []; continue
            if c == '(':
                self.i += 1
                if s.startswith('(', self.i) and not cmd.words:   # (( arithmetic ))
                    e = s.find('))', self.i); self.i = n if e < 0 else e + 2; continue
                m = re.compile(r'\s*\)').match(s, self.i)
                if cmd.words and m: cmd = Cmd(); self.i = m.end(); continue   # name() { ... }
                finish(); depth += 1; self.out.append(Cmd('push')); continue
            if c == ')':
                self.i += 1; finish()
                if depth: depth -= 1; self.out.append(Cmd('pop'))
                elif end == ')': return self.out
                continue
            if c in ';&|':
                if c == '&' and s.startswith('&>', self.i): self.i += 1; continue
                finish(); self.i += 1
                if s.startswith(';;', self.i - 1) and cases: self.i += 1; cases[-1] = True
                continue
            m = re.compile(r'\d*(<<<|<<-?|<\(|>\(|[<>]&-?|&?>>?\|?|<>?)').match(s, self.i)
            if m and m.group(1):
                op = m.group(1); self.i = m.end()
                if op in ('<(', '>('): Shell.sub(self, ')'); cmd.words.append('/dev/fd/0'); continue
                while self.i < n and s[self.i] in ' \t': self.i += 1
                start = self.i; w = ' '.join(self.word())
                if op in ('<<', '<<-'): docs.append((cmd, re.sub(r'[\'"\\]', '', s[start:self.i]), op == '<<-'))
                elif op == '<<<': cmd.stdin = w
                elif op == '<': cmd.infile = w
                elif '>' in op and '&' not in op: cmd.outfile = w
                if self.i == start and self.i < n and s[self.i] not in '\n;&|()<> \t': self.i += 1
                continue
            start = self.i; words = self.word()
            if self.i == start: self.i += 1; continue
            if s.startswith('(', self.i) and re.fullmatch(r'\w+\+?=', s[start:self.i]):       # name=(a list)
                self.i += 1; items = []
                while self.i < n and s[self.i] != ')':
                    at = self.i
                    if s[self.i] == '#': self.i = (s.find('\n', self.i) + 1 or n); continue
                    if not s[self.i].isspace(): items += self.word()
                    if self.i == at: self.i += 1
                self.i += 1; self.env[s[start:self.i].split('=')[0].rstrip('+')] = SPLIT.join(items); continue
            cmd.words += words
            w = [x for x in cmd.words if x not in KEYWORDS]
            if len(w) > 1 and w[0] == 'case' and s[start:self.i] == 'in': finish(); cases.append(True)
            elif s[start:self.i] == 'esac' and cases and len(cmd.words) == 1: cases.pop(); cmd = Cmd()
        finish()
        return self.out

    def assign(self, x):
        k, e, v = x.partition('=')
        if e and re.fullmatch(r'\w+\+?', k): self.env[k.rstrip('+')] = v
        if k == OK and v not in ('', '0'): self.out.append(Cmd('ok'))

    def heredoc(self, tag, dash):
        lines, s = [], self.s
        while self.i < len(s):
            e = s.find('\n', self.i); e = len(s) if e < 0 else e
            line = s[self.i:e]; self.i = e + 1
            if (line.lstrip('\t') if dash else line) == tag: break
            lines.append(line)
        return '\n'.join(lines)

    def sub(self, end):
        """A $( ) or ` `: list its commands too, and give the value when it is only the script's own folder."""
        start = self.i
        if end == '`':
            e = self.s.find('`', start); e = len(self.s) if e < 0 else e
            inner = Shell(self.s[start:e].replace('\\`', '`'), dict(self.env), self.here); inner.parse(); self.i = e + 1
        else:
            inner = Shell(self.s, dict(self.env), self.here); inner.i = start; inner.parse(')'); self.i = inner.i
        self.out.append(Cmd('push')); self.out += inner.out; self.out.append(Cmd('pop'))
        real = [c.words for c in inner.out if c.words]
        if real and real[0][0] == 'dirname' and len(real) == 1: return os.path.dirname(real[0][-1]) or '.'
        if real and real[0][0] == 'cd' and len(real) == 2 and real[1][0] == 'pwd': return real[0][-1]
        if real and len(real) == 1 and real[0][0] in ('which', 'realpath', 'readlink', 'echo'): return real[0][-1]
        if real == [['pwd']]: return '.'
        return ''

    def var(self, quoted):
        s = self.s; self.i += 1
        if s.startswith("'", self.i) and not quoted: return None
        if s.startswith('((', self.i):
            e = s.find('))', self.i); self.i = len(s) if e < 0 else e + 2; return '1'
        if s.startswith('(', self.i): self.i += 1; v = self.sub(')')
        elif s.startswith('{', self.i):
            level, e = 1, self.i + 1
            while e < len(s) and level: level += {'{': 1, '}': -1}.get(s[e], 0); e += 1
            body = s[self.i + 1:e - 1]; self.i = e
            m = re.match(r'(\w+|[@*])(\[[@*]\])?(.*)$', body, re.S)
            if not m: return ''
            v = self.env.get(m.group(1)); rest = m.group(3)
            if m.group(1) == 'BASH_SOURCE': v = self.env.get('0', '')
            if not v and re.match(r':?[-=]', rest): v = ''.join(Shell(rest.lstrip(':')[1:].strip('"'), self.env, self.here).word(True))
            v = v or ''
            if m.group(1) == '@' or m.group(2): return v
        else:
            m = re.compile(r'\w+|[@*#?$!-]').match(s, self.i)
            if not m: return '$'
            name = m.group(); name = name[0] if name[0].isdigit() else name
            self.i += len(name); v = self.env.get(name, '')
            if name == '@': return v
        return v if quoted else re.sub(r'[ \t\n]+', SPLIT, v.strip())

    def word(self, whole=False):
        s, n, buf, had = self.s, len(self.s), [], False
        while self.i < n:
            c = s[self.i]
            if c == "'":
                e = s.find("'", self.i + 1); e = n if e < 0 else e
                buf.append(s[self.i + 1:e]); self.i = e + 1; had = True
            elif c == '"':
                self.i += 1; had = True
                while self.i < n and s[self.i] != '"':
                    d = s[self.i]
                    if d == '\\' and self.i + 1 < n:
                        x = s[self.i + 1]; buf.append('' if x == '\n' else x if x in '"\\$`' else d + x); self.i += 2
                    elif d == '$': buf.append(self.var(True) or '')
                    elif d == '`': self.i += 1; buf.append(self.sub('`'))
                    else:
                        m = re.compile(r'[^"\\$`]+').match(s, self.i); buf.append(m.group()); self.i = m.end()
                self.i += 1
            elif c == '\\': buf.append(s[self.i + 1:self.i + 2].replace('\n', '')); self.i += 2
            elif c == '$': buf.append(self.var(False) or '')
            elif c == '`': self.i += 1; buf.append(self.sub('`'))
            elif whole: buf.append(c); self.i += 1
            elif c in ' \t\r\n;&|()<>': break
            else:
                m = re.compile(r'[^\s\'"\\$`;&|()<>]+').match(s, self.i); t = m.group(); self.i = m.end()
                if not buf and re.match(r'~(/|$)', t): t = os.path.expanduser('~') + t[1:]
                buf.append(t)
        t = ''.join(buf)
        return [x for x in t.split(SPLIT) if x] or ([''] if had else [])


class Checker:
    """Each method returns what heavy thing would run, or None."""

    def __init__(self): self.virtual, self.seen = {}, set()

    def read(self, path):
        if path in self.virtual: return self.virtual[path]
        try:
            if not os.path.isfile(path): return None
            with open(path, 'rb') as f: b = f.read(MAX_BYTES)
        except OSError: return None
        return None if b'\0' in b[:1024] else b.decode('utf-8', 'replace')

    def once(self, kind, path):
        if (kind, path) in self.seen or len(self.seen) >= MAX_FILES: return False
        self.seen.add((kind, path)); return True

    def shell(self, text, cwd, env=None, depth=0, here=None):
        if depth > MAX_DEPTH: return None
        cmds = Shell(text, dict(os.environ) if env is None else env, here).parse()
        stack, allowed = [], False
        for c in cmds:
            if c.scope == 'push': stack.append(cwd); continue
            if c.scope == 'pop': cwd = stack.pop() if stack else cwd; continue
            if c.scope == 'ok': allowed = depth == 0 or allowed; continue
            w = c.words
            if w and w[0] in ('cd', 'pushd'):
                to = [x for x in w[1:] if not re.match(r'-[LPq]?$|--$', x)]
                if to and to[0]: cwd = os.path.join(cwd, to[0])
                continue
            if c.stdin is not None:
                to = c.outfile if w[:1] == ['cat'] else next((x for x in w[1:] if x[0:1] != '-'), None) if w[:1] == ['tee'] else None
                if to: self.virtual[os.path.normpath(os.path.join(cwd, to))] = c.stdin
            # The pass counts only on the command itself, never from inside a script.
            if depth == 0 and (allowed or c.ok): continue
            stdin = c.stdin
            if stdin is None and c.infile: stdin = (cwd, c.infile)
            r = self.command(w, stdin, cwd, depth)
            if r: return r

    def command(self, w, stdin, cwd, depth):
        w = list(w)
        while w:
            name = os.path.basename(w[0])
            if name not in WRAPPERS: break
            if name == 'command' and w[1:2] and w[1] in ('-v', '-V'): return None
            takes, w = WRAPPERS[name].split(), w[1:]
            while w and (w[0].startswith('-') and len(w[0]) > 1 or name == 'env' and re.match(r'\w+=', w[0])):
                if w[0].startswith(OK + '=') and depth == 0 and w[0] not in (OK + '=', OK + '=0'): return None
                if name == 'env' and w[0] in ('-S', '--split-string'): w = ' '.join(w[1:]).split(); break
                w = w[2:] if w[0] in takes else w[1:]
            if name in ('timeout', 'gtimeout'): w = w[1:]
        if not w or not w[0]: return None
        prog, args = w[0], w[1:]; name = os.path.basename(prog)
        if name in SHELLS: return self.run_shell(args, stdin, cwd, depth)
        if name in ('.', 'source'): return self.script(args[0], args[1:], cwd, depth, 'sh') if args else None
        if name == 'eval': return self.shell(' '.join(args), cwd, None, depth + 1) if args else None
        if PYTHON.match(name): return self.run_python(args, stdin, cwd, depth)
        if name in ('uv', 'uvx', 'pipx'): return self.run_uv(name, args, stdin, cwd, depth)
        if name in ('poetry', 'pdm', 'hatch', 'rye', 'pixi') and args[:1] == ['run']: return self.command(args[1:], stdin, cwd, depth)
        if name in ('conda', 'mamba', 'micromamba') and args[:1] == ['run']:
            a = args[1:]
            while a and a[0].startswith('-'): a = a[2:] if a[0] in ('-n', '-p', '--name', '--prefix') else a[1:]
            return self.command(a, stdin, cwd, depth)
        if name == 'ollama': return 'a local language model (ollama)' if args[:1] in (['run'], ['serve']) and not HARMLESS & set(args) else None
        if name == 'find':
            for k, x in enumerate(args):
                if x in ('-exec', '-execdir', '-ok'): return self.command(args[k + 1:], None, cwd, depth)
            return None
        if name == 'orca' and args[:1] == ['terminal'] and not {'--environment', '--pairing-code'} & set(args):
            return self.shell(args[args.index('--command') + 1], cwd, None, depth + 1) if '--command' in args[:-1] else None
        if name == 'tmux' or name == 'screen':
            k = next((k for k, x in enumerate(args) if x in ('new', 'new-session', 'new-window', 'neww', 'split-window', '-dm', '-dmS')), None)
            if k is None: return None
            return self.shell(args[-1], cwd, None, depth + 1) if ' ' in args[-1] else \
                next((r for j in range(k + 1, len(args)) for r in [self.command(args[j:], None, cwd, depth + 1)] if r), None)
        if name in ('npm', 'pnpm', 'yarn', 'bun'): return self.package_script(args, cwd, depth)
        if PROGRAMS.match(name):
            return None if args and set(args) <= HARMLESS else f'{name}'
        path = os.path.normpath(os.path.join(cwd, prog))
        if '/' in prog and (path in self.virtual or os.path.isfile(path)): return self.script(prog, args, cwd, depth)
        return None

    def run_shell(self, args, stdin, cwd, depth):
        while args and args[0][:1] in '-+' and args[0]:
            a = args[0]
            if re.fullmatch(r'-[a-zA-Z]*c[a-zA-Z]*', a):
                rest = [x for x in args[1:] if x]
                if not rest: return None
                env = dict(os.environ); env['@'] = SPLIT.join(rest[2:]); env.update({str(k): v for k, v in enumerate(rest[1:10])})
                return self.shell(rest[0], cwd, env, depth + 1)
            if a == '-s': args = []; break
            args = args[2:] if a in ('-o', '+o', '-O', '--rcfile') else args[1:]
        if args: return self.script(args[0], args[1:], cwd, depth, 'sh')
        text = self.stdin_text(stdin)
        return self.shell(text, cwd, None, depth + 1) if text else None

    def stdin_text(self, stdin):
        return self.read(os.path.normpath(os.path.join(*stdin))) if isinstance(stdin, tuple) else stdin

    def script(self, path, args, cwd, depth, kind=None):
        """Read a script file and check what it would run."""
        full = os.path.normpath(os.path.join(cwd, path)); text = self.read(full)
        if not text: return None
        if kind is None:
            first = text[:200].split('\n', 1)[0]
            if first.startswith('#!'):
                first = first[2:].strip()
                # `#!/usr/bin/env -S uv run --with x --script` names packages too.
                if re.search(r'\buvx?\b', first): return self.command(first.split() + [full], None, cwd, depth)
                kind = 'py' if 'python' in first else 'sh' if re.search(r'\b(ba|z|da|k)?sh\b', first) else None
            else: kind = {'.py': 'py', '.sh': 'sh', '.command': 'sh', '.zsh': 'sh', '.bash': 'sh'}.get(os.path.splitext(full)[1])
        if kind == 'py': return self.python_file(full, text, cwd, depth)
        if kind != 'sh' or depth >= MAX_DEPTH or not self.once('sh ' + SPLIT.join(args), full): return None
        env = dict(os.environ); env['0'] = full; env['@'] = env['*'] = SPLIT.join(args)
        env.update({str(k): v for k, v in enumerate(args[:9], 1)})
        r = self.shell(text, cwd, env, depth + 1, os.path.dirname(full))
        return r and (r if ' in ' in r else f'{r}, in {os.path.basename(full)}')

    def run_python(self, args, stdin, cwd, depth):
        while args and args[0].startswith('-') and args[0] != '-':
            a = args[0]
            if a in ('-h', '--help', '-V', '--version'): return None
            if a == '-m' or a.startswith('-m') and len(a) > 2:
                mod = (args[1] if len(args) > 1 else '') if a == '-m' else a[2:]
                top = mod.split('.')[0]
                if top in MODULES and not self.local(top, [cwd]): return mod
                f = self.local(mod, [cwd])
                return self.python_file(f, self.read(f) or '', cwd, depth) if f else None
            if re.fullmatch(r'-[bBdEiIOqsSuvx]*c', a): return self.python(args[1], [cwd], cwd, depth) if len(args) > 1 else None
            args = args[2:] if a in ('-W', '-X') else args[1:]
        if args and args[0] != '-' and args[0] != '/dev/stdin':
            full = os.path.normpath(os.path.join(cwd, args[0]))
            if os.path.isdir(full): full = os.path.join(full, '__main__.py')
            text = self.read(full)
            return self.python_file(full, text, cwd, depth) if text else None
        text = self.stdin_text(stdin)
        return self.python(text, [cwd], cwd, depth) if text else None

    def python_file(self, full, text, cwd, depth):
        if not self.once('py', full): return None
        here = os.path.dirname(full)
        if os.path.basename(full) == 'main.py' and os.path.basename(here).lower() == 'comfyui': return 'ComfyUI'
        r = self.python(text, [here], cwd, depth)
        return r and (r if ' in ' in r else f'{r}, in {os.path.basename(full)}')

    def local(self, mod, dirs):
        for d in dirs:
            p = os.path.join(d, *mod.split('.'))
            for f in (p + '.py', os.path.join(p, '__main__.py'), os.path.join(p, '__init__.py')):
                if f in self.virtual or os.path.isfile(f): return f

    def python(self, text, dirs, cwd, depth, top_only=False):
        """Imports and launched programs in Python code. In a module the code imports, only what runs on import counts."""
        names, runs = [], []
        try: tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):    # newer syntax than the system python knows
            for line in text.split('\n'):
                for p in line.split(';'):
                    if top_only and line[:1].isspace(): continue
                    m = re.match(r'\s*(?:import\s+([\w., ]+)|from\s+([\w.]+)\s+import\b)', p)
                    if m: names += [x.split()[0] for x in (m.group(1) or m.group(2)).split(',') if x.split()]
        else:
            todo = list(tree.body); dirs = list(dirs); paths = 'sys.path' in text
            for n in todo:          # grows as it goes
                if isinstance(n, ast.Import): names += [a.name for a in n.names]; continue
                if isinstance(n, ast.ImportFrom):
                    if n.module: names.append(n.module)
                    if n.level: names += [a.name for a in n.names]
                    continue
                if top_only and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)): continue
                if isinstance(n, ast.If):
                    t = ast.dump(n.test)
                    if 'TYPE_CHECKING' in t or top_only and "'__main__'" in t: todo += n.orelse; continue
                if paths and isinstance(n, (ast.Expr, ast.Assign, ast.AugAssign)):
                    parts = list(ast.walk(n))
                    if any(isinstance(x, ast.Attribute) and x.attr == 'path' and getattr(x.value, 'id', '') == 'sys' for x in parts):
                        for c in parts:
                            if isinstance(c, ast.Constant) and isinstance(c.value, str) and 0 < len(c.value) < 300:
                                dirs += [os.path.normpath(os.path.join(b, os.path.expanduser(c.value))) for b in (dirs[0], os.path.dirname(dirs[0]), cwd)]
                if isinstance(n, ast.Call): self.call(n, names, runs)
                todo += ast.iter_child_nodes(n)
        follow = []
        for m in names:
            f = self.local(m, dirs) or self.local(m.split('.')[0], dirs)
            if f: follow.append(f)
            elif m.split('.')[0] in MODULES: return m
        for f in follow:
            if self.once('import', f):
                r = self.python(self.read(f) or '', [os.path.dirname(f)] + dirs, cwd, depth, True)
                if r: return r if ' in ' in r else f'{r}, in {os.path.basename(f)}'
        if top_only or depth >= MAX_DEPTH: return None
        for r in runs:
            r = self.command(r, None, cwd, depth + 1) if isinstance(r, list) else self.shell(r, cwd, None, depth + 1)
            if r: return r

    @staticmethod
    def call(n, names, runs):
        f = n.func; fn = f.attr if isinstance(f, ast.Attribute) else getattr(f, 'id', '')
        if not n.args: return
        a = n.args[0]; text = lambda x: x.value if isinstance(x, ast.Constant) and isinstance(x.value, str) else None
        if fn in ('import_module', '__import__') and text(a): names.append(text(a))
        elif fn in ('run', 'Popen', 'call', 'check_call', 'check_output', 'system', 'popen', 'getoutput'):
            if text(a): runs.append(text(a))
            elif isinstance(a, (ast.List, ast.Tuple)) and a.elts:
                w = ['python3' if isinstance(x, ast.Attribute) and x.attr == 'executable' else text(x) or '' for x in a.elts]
                if w[0]: runs.append(w)

    def run_uv(self, name, args, stdin, cwd, depth):
        sub = name == 'uvx'; tool = sub or name == 'pipx'; script = False
        while args:
            a = args[0]
            if not a.startswith('-'):
                if sub: break
                if a == 'tool' and name == 'uv': tool = True; args = args[1:]; continue
                if a != 'run' and not (a == 'x' and tool): return None
                sub = True; args = args[1:]; continue
            if a in ('-m', '--module'): return self.run_python(['-m'] + args[1:], stdin, cwd, depth)
            if a == '--': args = args[1:]; break
            if a in ('-h', '--help', '-V', '--version'): return None
            if a in ('-s', '--script'): script = True
            k, e, v = a.partition('=')
            if not e and k in UV_VALUES: v = args[1] if len(args) > 1 else ''; args = args[1:]
            args = args[1:]
            if k in ('--with', '-w', '--from', '--with-editable', '--spec'):
                for p in v.split(','):
                    if self.package(p): return p
            if k == '--with-requirements':
                for p in (self.read(os.path.normpath(os.path.join(cwd, v))) or '').split('\n'):
                    if self.package(p): return p.strip()
            if k == '--directory': cwd = os.path.join(cwd, v)
        if not args: return None
        if tool: return args[0] if self.package(args[0]) else self.command(args, stdin, cwd, depth)
        if script or args[0] == '-' or args[0].endswith('.py'): return self.run_python(args, stdin, cwd, depth)
        return self.command(args, stdin, cwd, depth)

    @staticmethod
    def package(p):
        m = re.match(r'[\s"\']*([A-Za-z0-9][\w.-]*)', p)
        return bool(m) and re.sub(r'[-.]+', '_', m.group(1)).lower() in PACKAGES

    def package_script(self, args, cwd, depth):
        if args[:1] == ['--prefix'] or args[:1] == ['-C']: cwd = os.path.join(cwd, *args[1:2]); args = args[2:]
        key = args[1] if args[:1] in (['run'], ['run-script']) and len(args) > 1 else args[0] if args else ''
        if depth >= MAX_DEPTH or not key: return None
        d = os.path.abspath(cwd)
        while not os.path.isfile(os.path.join(d, 'package.json')):
            if d == os.path.dirname(d): return None
            d = os.path.dirname(d)
        try: s = json.loads(self.read(os.path.join(d, 'package.json')) or '{}').get('scripts', {}).get(key)
        except (ValueError, AttributeError): return None
        return self.shell(s, d, None, depth + 1) if isinstance(s, str) else None


def reason(event):
    """The refusal to show the agent, or None to let the command through."""
    if event.get('tool_name') not in ('Bash', 'Monitor'): return None
    command = event['tool_input']['command']
    if not isinstance(command, str): return None
    found = Checker().shell(command, event.get('cwd') or os.getcwd())
    if not found: return None
    return (f'Not started: this would run heavy work on this Mac ({found[:160]}), and heavy work (speech, language, image and video models, '
            f'and Blender) runs on the Linux machine. Use your project\'s remote runner, or wait if that machine is off or busy; '
            f'{OK}=1 in front of the command may be used only when the owner has said so in their own words for this job.')


def main():
    signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
    signal.setitimer(signal.ITIMER_REAL, 2)
    try:
        why = reason(json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace')))
        if why: print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny', 'permissionDecisionReason': why}}), flush=True)
    except BaseException: pass
    os._exit(0)


if __name__ == '__main__': main()
