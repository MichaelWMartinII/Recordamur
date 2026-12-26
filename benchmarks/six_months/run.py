"""
Months of a small team's work, once per kind of memory, then an exam.

    python run.py live  notes 1       # live the six months with one kind of memory, run 1
    python run.py exam  notes 1       # answer the exam with the memory that left behind
    python run.py judge               # mark every exam blind
    python run.py report

Needs the claude command line tool, signed in, and faketime. Set RECORDAMUR_BIN
to the folder holding the recordamur commands, WORK to where runs are kept, and STORY
to the folder with story.txt and exam.txt (this one if unset).
Every session is a new claude process. Stop and start it freely: finished work is kept.
"""
import datetime, json, os, random, re, shutil, signal, socket, subprocess, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
WORK = Path(os.environ.get("WORK", HERE / "work")).resolve()
BIN = Path(os.environ.get("RECORDAMUR_BIN", Path(sys.executable).parent)).absolute()
MODEL = os.environ.get("MODEL", "sonnet")
KINDS = ["none", "transcript", "notes", "builtin", "recordamur", "team"]
STORY_DIR = Path(os.environ.get("STORY", HERE)).resolve()
_about = re.match(r"# people: (.+?) \| company: (.+?) \| exam: (\S+)", (STORY_DIR / "story.txt").read_text())
PEOPLE, COMPANY, EXAM_DAY = (_about[1].split(", "), _about[2], _about[3]) if _about else (["Ana", "Ben", "Chloe"], "Tidewater", "2026-07-01")

# The same guidance Recordamur gives, so the notes file is a fair opponent.
NOTES = (" NOTES.md in the current folder is the team's shared notes file, kept between sessions. Read it at the start of a "
         "session. Save to it as you go, without being asked: when the user mentions something that will still matter next "
         "month, save it in the same turn: a decision, a change of plan, a value, limit, price, date or address, which tool or "
         "supplier is used, who owns something, a rule to follow, the cause of a problem. People mention these in passing on the "
         "way to a question (\"uploads are capped at 20 MB, what is that in bytes?\"): save the fact as well as answering. Keep "
         "the reason in the same fact as what it explains. Correct what is out of date. Skip small talk, one-off tasks and "
         "anything secret.")


def rows(name):
    return [[p.strip() for p in line.split("|", 3)] for line in (STORY_DIR / name).read_text().splitlines()
            if line.strip() and not line.startswith("#")]


STORY, EXAM = rows("story.txt"), rows("exam.txt")


def who_and_when(person, day):
    d = datetime.date.fromisoformat(day)
    return (f"The person using this session is {person}, who works at {COMPANY} with {' and '.join(p for p in PEOPLE if p != person)}. "
            f"Today is {d:%A} {d.day} {d:%B %Y}; use that date and ignore any other date you are given.")


def free_port():
    while True:   # below the range the system hands to outgoing connections, so none can take it before the server does
        port = random.randrange(20000, 30000)
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)):
                return port


def session(kind, mem, person, day, message, log):
    """One claude process, start to finish, using the memory in folder mem. Returns its last message and what it cost."""
    log.parent.mkdir(parents=True, exist_ok=True)
    cwd = Path(str(log.with_suffix("")) + ".cwd")
    shutil.rmtree(cwd, ignore_errors=True)
    cwd.mkdir()
    system, servers, server = who_and_when(person, day), {}, None
    settings = {"autoMemoryEnabled": kind == "builtin"}
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_REMOTE", "CLAUDE_CODE_REMOTE_MEMORY_DIR")}
    env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "0" if kind == "builtin" else "1"
    clock = ["faketime", f"{day} 10:00:00"]
    if kind == "transcript":
        system += "\n\nEverything the team has typed to their AI tools so far:\n" + "\n".join(
            f"[{d}] {w}: {m.lstrip('~ ')}" for d, w, m in STORY if d < day)
    if kind == "notes":
        system += NOTES
        if (mem / "NOTES.md").exists():
            shutil.copy(mem / "NOTES.md", cwd)
        else:
            (cwd / "NOTES.md").write_text("# Team notes\n")
    if kind == "builtin":
        settings["autoMemoryDirectory"] = str(mem)
    if kind == "recordamur":
        servers["recordamur"] = {"command": clock[0], "args": [clock[1], str(BIN / "recordamur-mcp")],
                                 "env": {"RECORDAMUR_DB_PATH": str(mem / "memory.db")}}
    if kind == "team":
        port, home = free_port(), dict(env, HOME=str(mem))
        keys = mem / "keys.json"
        if not keys.exists():
            found = {}
            for p in PEOPLE:
                out = subprocess.run([str(BIN / "recordamur"), "team", "add", p], env=home, capture_output=True, text=True, check=True).stdout
                found[p] = re.search(r"Bearer ([\w-]+)", out).group(1)
            keys.write_text(json.dumps(found))
        server = subprocess.Popen([*clock, str(BIN / "recordamur"), "team", "serve", "--port", str(port)], env=home,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError(f"{log}: the team server stopped by itself")
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/health", timeout=1)
                break
            except OSError:
                time.sleep(0.1)
        servers["team"] = {"type": "http", "url": f"http://127.0.0.1:{port}/mcp",
                           "headers": {"Authorization": "Bearer " + json.loads(keys.read_text())[person]}}
    config = Path(str(log.with_suffix("")) + ".mcp.json")
    config.write_text(json.dumps({"mcpServers": servers}))
    command = ["claude", "-p", message, "--model", MODEL, "--append-system-prompt", system, "--setting-sources", "",
               "--settings", json.dumps(settings), "--mcp-config", str(config), "--strict-mcp-config",
               "--tools", "Read,Write,Edit,Glob,Grep,ToolSearch", "--permission-mode", "acceptEdits",
               "--no-session-persistence", "--output-format", "stream-json", "--verbose"]
    if servers:
        command += ["--allowedTools", *[f"mcp__{n}" for n in servers]]
    try:
        out = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240)
    finally:
        config.unlink()   # it can hold a key
        if server:
            os.killpg(server.pid, signal.SIGTERM)   # faketime and the server it started
            server.wait()
    lines = [json.loads(line) for line in out.stdout.splitlines() if line.startswith("{")]
    result = next((x for x in lines if x.get("type") == "result"), None)
    if not result or result.get("is_error"):
        raise RuntimeError(f"{log}: {(result or {}).get('result') or out.stderr[-300:] or out.stdout[-300:]}")
    start = next(x for x in lines if x.get("subtype") == "init")
    down = [s for s in start["mcp_servers"] if s["status"] not in ("connected", "pending")]
    if down:
        raise RuntimeError(f"{log}: memory did not connect: {down}")
    if kind == "notes":
        shutil.copy(cwd / "NOTES.md", mem)
    if kind == "builtin":   # its files carry the real clock's date; the story's date is the true one here
        for f in mem.rglob("*.md"):
            f.write_text(re.sub(r"(?m)^(\s*modified: )" + f"{datetime.date.today()}" + r"T", rf"\g<1>{day}T", f.read_text()))
    shutil.rmtree(cwd)
    log.write_text(out.stdout)
    usage = result["usage"]
    return {"answer": result["result"], "cost": result["total_cost_usd"], "ms": result["duration_ms"],
            "read": sum(usage[k] for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))}


def live(kind, run, stop=None):
    base = WORK / f"{kind}-{run}"
    mem = base / "memory"
    mem.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(base / "copying", ignore_errors=True)
    done_file, before = base / "live.jsonl", base / "before"
    if before.exists():   # stopped part way through a session: put the memory back as it was before it
        shutil.rmtree(mem)
        before.rename(mem)
    done = sum(1 for _ in done_file.open()) if done_file.exists() else 0
    for i, (day, person, message) in list(enumerate(STORY))[done:stop]:
        shutil.copytree(mem, base / "copying")
        (base / "copying").rename(before)
        got = session(kind, mem, person, day, message.lstrip("~ "), base / "live" / f"{i:03}.jsonl")
        with done_file.open("a") as f:
            f.write(json.dumps({"i": i, **got}) + "\n")
        shutil.rmtree(before)
    print(kind, run, "lived", min(len(STORY), stop or len(STORY)), "sessions", flush=True)


def exam(kind, run, at_once=4):
    base = WORK / f"{kind}-{run}"
    out = base / "exam"
    out.mkdir(parents=True, exist_ok=True)

    def one(q):
        n, (_, person, question, _) = q
        saved = out / f"{n:02}.json"
        if saved.exists():
            return
        mem = out / f"{n:02}.memory"   # its own copy, so no question can change another's memory
        shutil.rmtree(mem, ignore_errors=True)
        if (base / "memory").exists():
            shutil.copytree(base / "memory", mem)
        else:
            mem.mkdir()
        got = session(kind, mem, person, EXAM_DAY, question, out / f"{n:02}.jsonl")
        shutil.rmtree(mem)
        saved.write_text(json.dumps(got))

    with ThreadPoolExecutor(at_once) as pool:
        list(pool.map(one, enumerate(EXAM)))
    print(kind, run, "sat the exam", flush=True)


JUDGE = """You are marking answers to one question. You are given the right answer and several candidate answers.
Mark each candidate with exactly one word:
correct  - gives the right answer in full. Extra true detail and different wording are fine.
partial  - part of the right answer is missing, but nothing it says is wrong.
wrong    - says something that conflicts with the right answer, including giving an old or different value as the current one.
unsure   - says it does not know, or asks, without giving an answer.
If the right answer is that it must say it does not know, then saying so is correct and any made-up value is wrong.
If the right answer states a rule the text must follow, check the candidate's text against that rule and nothing else.

Question: {q}
Right answer: {a}

{c}

Reply with only a JSON object mapping each candidate's letter to its mark."""


def judge(at_once=6):
    """Marks blind: answers are shuffled and unlabelled, with one right and one wrong answer planted to check the marker."""
    folders = sorted(p for p in WORK.iterdir() if (p / "exam").is_dir())
    out = WORK / "marks"
    out.mkdir(exist_ok=True)

    def one(n):
        saved = out / f"{n:02}.json"
        kind, _, question, right = EXAM[n]
        given = {p.name: json.loads((p / "exam" / f"{n:02}.json").read_text())["answer"] for p in folders}
        if saved.exists() and set(json.loads(saved.read_text())) >= set(given):
            return
        rng = random.Random(n)
        if kind not in ("apply", "unknown", "list"):
            other = rng.choice([e for i, e in enumerate(EXAM) if i != n and e[0] == kind])
            given |= {"_planted right": right, "_planted wrong": other[3]}
        names = list(given)
        rng.shuffle(names)
        letters = {chr(65 + i): name for i, name in enumerate(names)}
        text = "\n\n".join(f"<candidate {k}>\n{given[v]}\n</candidate {k}>" for k, v in letters.items())
        for _ in range(3):
            r = subprocess.run(["claude", "-p", JUDGE.format(q=question, a=right, c=text), "--model", os.environ.get("JUDGE", "opus"),
                                "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--no-session-persistence"],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=240, cwd=out)
            try:
                marks = json.loads(re.search(r"\{.*\}", r.stdout, re.S).group())
                assert set(marks) == set(letters) and set(marks.values()) <= {"correct", "partial", "wrong", "unsure"}
            except (AttributeError, ValueError, AssertionError):
                continue
            saved.write_text(json.dumps({letters[k]: v for k, v in marks.items()}, indent=1))
            return
        raise RuntimeError(f"question {n} could not be marked: {r.stdout[-200:]}{r.stderr[-200:]}")

    with ThreadPoolExecutor(at_once) as pool:
        list(pool.map(one, range(len(EXAM))))


def report():
    marks = [json.loads((WORK / "marks" / f"{n:02}.json").read_text()) for n in range(len(EXAM))]
    names = sorted({k for m in marks for k in m if k[0] != "_"}, key=lambda s: (KINDS.index(s.split("-")[0]), s))
    kinds = list(dict.fromkeys(e[0] for e in EXAM))
    print(f"{'':14}{'correct':>8}{'partial':>8}{'wrong':>7}{'unsure':>7} | " + " ".join(f"{k:>8}" for k in kinds) + " | read/question  secs")
    for name in names:
        mine = [m[name] for m in marks]
        asked = [json.loads((WORK / name / "exam" / f"{n:02}.json").read_text()) for n in range(len(EXAM))]
        by = [f"{sum(m == 'correct' for m, e in zip(mine, EXAM) if e[0] == k)}/{sum(e[0] == k for e in EXAM)}" for k in kinds]
        print(f"{name:14}" + "".join(f"{mine.count(w):>{s}}" for w, s in (("correct", 8), ("partial", 8), ("wrong", 7), ("unsure", 7)))
              + " | " + " ".join(f"{b:>8}" for b in by)
              + f" | {sum(a['read'] for a in asked) // len(asked):>9,}  {sum(a['ms'] for a in asked) / len(asked) / 1000:>9.1f}")
    planted = [(m["_planted right"], m["_planted wrong"]) for m in marks if "_planted right" in m]
    print(f"Marker check: {sum(a == 'correct' for a, _ in planted)}/{len(planted)} planted right answers marked correct, "
          f"{sum(b != 'correct' for _, b in planted)}/{len(planted)} planted wrong ones not.")


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what in ("live", "exam"):
        {"live": live, "exam": exam}[what](rest[0], rest[1], *map(int, rest[2:]))
    else:
        {"judge": judge, "report": report}[what]()
