"""Read committed Git objects without importing or executing project sources."""
import ast
from functools import lru_cache
import importlib
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile
from urllib.parse import quote
from tree_sitter import Language, Parser
from engine import Passage, Index

BUNDLED = Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/native/git/cmd/git.exe"
if not shutil.which("git") and BUNDLED.exists():
    os.environ["PATH"] = str(BUNDLED.parent) + os.pathsep + os.environ["PATH"]

GRAMMARS = {"js":"javascript","jsx":"javascript","mjs":"javascript","ts":"typescript","tsx":"tsx",
            "go":"go","java":"java","cpp":"cpp","cc":"cpp","hpp":"cpp","h":"c","c":"c","rs":"rust"}
TEXT = set("py pyw md mdx txt rst sql kt swift rb php cs scala html css vue sh toml yml yaml".split())
SKIP = {".git","vendor","node_modules","dist","target","build",".venv","venv","generated","coverage"}
DECLARATIONS = {"class_declaration", "class_definition", "function_declaration", "function_definition",
                "function_item", "method_definition", "method_declaration", "constructor_declaration",
                "interface_declaration", "class_specifier", "struct_item", "impl_item", "arrow_function",
                "function_expression", "type_declaration"}


def use_file(path):
    file = PurePosixPath(path)
    name = file.name.lower()
    return (not SKIP.intersection(part.lower() for part in file.parts)
            and not re.search(r"(\.min\.|\.env|private.key|credential|secret|password|\.lock\.)", name)
            and (file.suffix.lower()[1:] in TEXT | GRAMMARS.keys() or name.startswith("readme")))


def scrub(s):
    s = re.sub(r"(?is)-----BEGIN [^-]*PRIVATE KEY-----.*?-----END [^-]*PRIVATE KEY-----", "[redacted]", s)
    s = re.sub(r"(?i)\b(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9_-]{16,}", "[redacted]", s)
    return re.sub(r"""(?i)((?:api_?key|password|secret|access_?token)\s*[:=]\s*['"])[^'"\n]+""",
                  r"\1[redacted]", s)


def git(root, *args, stdin=None, timeout=45):
    env = {**os.environ, "GIT_TERMINAL_PROMPT":"0", "GIT_OPTIONAL_LOCKS":"0",
           "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":os.devnull,
           "GIT_ALLOW_PROTOCOL":"https", "GIT_NO_LAZY_FETCH":"1"}
    command = ["git", "-c", "core.hooksPath="+os.devnull, "-c", "core.fsmonitor=false",
               "-c", "credential.helper=", "-c", "core.quotePath=false", *args]
    proc = subprocess.run(command, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          cwd=root, env=env, timeout=timeout)
    if proc.returncode:
        raise ValueError("Git could not read this repository. Check the path, published URL and commit history.")
    return proc.stdout


@lru_cache(maxsize=12)
def parser(ext):
    name = GRAMMARS[ext]
    mod = importlib.import_module("tree_sitter_" + ("typescript" if name == "tsx" else name))
    get = getattr(mod, "language_" + name if name in ("typescript","tsx") else "language")
    return Parser(Language(get()))


def declarations(text, ext):
    if ext in ("py","pyw"):
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):
            return
        for obj in ast.walk(tree):
            if isinstance(obj, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                first = min([obj.lineno] + [d.lineno for d in obj.decorator_list])
                yield first, obj.end_lineno, obj.name
    elif ext in GRAMMARS:
        stack = [parser(ext).parse(text.encode("utf8")).root_node]
        while stack:
            node = stack.pop()
            stack.extend(reversed(node.named_children))
            if node.type not in DECLARATIONS:
                continue
            name = node.child_by_field_name("name")
            if not name and node.type in ("arrow_function","function_expression"):
                node = node.parent
                name = node.child_by_field_name("name")
            if not name:
                name = node.child_by_field_name("declarator")
            symbol = name.text.decode("utf8","replace").split("(")[0].strip() if name else ""
            yield node.start_point.row+1, node.end_point.row+1, symbol[:90]


def parts(text, ext):
    """Keep declarations whole where possible. Preserve imports and module-level behavior."""
    lines = text.splitlines()
    spans = sorted(declarations(text, ext))
    # Split large containing classes at method boundaries.
    spans = [(a,b,s) for a,b,s in spans if b-a < 25 or not any(a<c<=d<=b for c,d,_ in spans)]
    used = set()
    def emit(a,b,s):
        while a <= b:
            end = min(a+39, b)
            if end < b:
                end = next((n for n in range(end, a+15, -1) if not lines[n-1].strip()), end)
            while a <= end and not lines[a-1].strip():
                a += 1
            if a <= end:
                yield a, s, "\n".join(lines[a-1:end]).rstrip()
            a = end+1
    for a,b,s in spans:
        used.update(range(a,b+1))
        yield from emit(a,b,s)
    first = 1
    for n, line in enumerate(lines + [""],1):
        if n in used or n > len(lines) or re.match(r"^#{1,5} ", line):
            yield from emit(first, n-1, "")
            first = n if n not in used else n+1


def read_tree(root, url=""):
    sha = git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip()
    files, total = [], 0
    for row in git(root,"ls-tree","-rlz",sha).split(b"\0"):
        if not row:
            continue
        meta, raw = row.split(b"\t",1)
        mode, kind, oid, size = meta.split()
        path = raw.decode("utf8","replace")
        if mode not in (b"100644", b"100755") or not use_file(path) or int(size) > 180000:
            continue
        if len(files) >= 500 or total+int(size) > 10000000:
            raise ValueError("Use a smaller repository (up to 500 source files or 10 MB of text).")
        files.append((path,oid))
        total += int(size)
    if not files:
        raise ValueError("No supported source files at HEAD.")
    raw = git(root, "cat-file","--batch",stdin=b"".join(oid+b"\n" for _,oid in files))
    pos, items = 0, []
    for path, _ in files:
        end = raw.index(b"\n",pos)
        size = int(raw[pos:end].split()[-1])
        content = raw[end+1:end+1+size]
        pos = end+2+size
        if b"\0" in content:
            continue
        fname = PurePosixPath(path)
        ext = fname.suffix.lower()[1:]
        kind = "readme" if fname.name.lower().startswith("readme") or ext in ("md","rst","txt") else "code"
        for line, symbol, body in parts(scrub(content.decode("utf-8-sig","replace")),ext):
            href = f"{url}/blob/{sha}/{quote(path)}#L{line}" if url else ""
            items.append(Passage(path,kind,body[:5000],symbol,sha,line,url=href))
            if len(items) > 2400:
                raise ValueError("More than 2,400 code sections. Try a smaller repository.")
    log = git(root,"log","-60","--no-renames","--format=%x1e%H%x1f%B%x1f","--name-only",sha)
    known = {path for path,_ in files}
    for entry in log.decode("utf8","replace").split("\x1e"):
        fields = entry.split("\x1f",2)
        if len(fields) != 3:
            continue
        rev, message, names = fields
        if not re.fullmatch("[0-9a-f]{40,64}",rev):
            continue
        for path in names.splitlines():
            if path in known and len(items) < 3200:
                items.append(Passage(path,"history",scrub(message.strip())[:1600],commit=rev,
                                     url=f"{url}/commit/{rev}" if url else ""))
    return items


def remote_url(value):
    match = re.fullmatch(r"https://github\.com/([a-zA-Z0-9_-]+)/([a-zA-Z0-9_.-]+?)(?:\.git)?/?", value)
    if not match or match[2] in (".", ".."):
        raise ValueError("Use a public https://github.com/owner/repository URL.")
    return "https://github.com/" + match[1] + "/" + match[2]


def build(value):
    value = str(value).strip().strip('"')
    if "://" in value:
        url = remote_url(value)
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp,"clone","--no-checkout","--depth=60","--single-branch","--no-tags","--",url,"project",timeout=180)
            passages = read_tree(Path(tmp)/"project",url)
        name = url.split("github.com/")[1]
    else:
        if not value or value.startswith(("\\\\","//")):
            raise ValueError("Choose a local folder with a .git directory.")
        root = Path(value).expanduser().resolve()
        if not (root/".git").exists():
            raise ValueError("Choose the repository root containing .git.")
        passages = read_tree(root)
        name = root.name
    return Index(passages,name)


def demo():
    from fixtures import example_git
    return build(example_git())
