import sys
import os
import subprocess

BUILTINS = {"exit", "echo", "type", "pwd", "cd", "jobs"}

# Redirection operators recognised by the tokenizer.
REDIR_OPS = {">", ">>", "1>", "1>>", "2>", "2>>"}


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------
def tokenize(line):
    """Split a command line into tokens, honouring quoting rules.

    Returns a list of (kind, value) pairs where kind is 'w' (word) or
    'o' (operator). Operators are |, &, and the redirection operators.
    """
    tokens = []
    cur = None  # current word buffer; None means "no word started yet"
    i = 0
    n = len(line)

    def flush():
        nonlocal cur
        if cur is not None:
            tokens.append(("w", cur))
            cur = None

    while i < n:
        c = line[i]

        if c == "'":
            cur = cur or ""
            i += 1
            while i < n and line[i] != "'":
                cur += line[i]
                i += 1
            i += 1  # skip closing quote
        elif c == '"':
            cur = cur or ""
            i += 1
            while i < n and line[i] != '"':
                if line[i] == "\\" and i + 1 < n and line[i + 1] in '\\$"`\n':
                    cur += line[i + 1]
                    i += 2
                else:
                    cur += line[i]
                    i += 1
            i += 1  # skip closing quote
        elif c == "\\":
            cur = cur or ""
            if i + 1 < n:
                cur += line[i + 1]
                i += 2
            else:
                i += 1
        elif c.isspace():
            flush()
            i += 1
        elif c == "|":
            flush()
            tokens.append(("o", "|"))
            i += 1
        elif c == "&":
            flush()
            tokens.append(("o", "&"))
            i += 1
        elif c == ">":
            flush()
            if i + 1 < n and line[i + 1] == ">":
                tokens.append(("o", ">>"))
                i += 2
            else:
                tokens.append(("o", ">"))
                i += 1
        elif c in "12" and cur is None and i + 1 < n and line[i + 1] == ">":
            # fd-prefixed redirection: 1> 1>> 2> 2>>
            fd = c
            if i + 2 < n and line[i + 2] == ">":
                tokens.append(("o", fd + ">>"))
                i += 3
            else:
                tokens.append(("o", fd + ">"))
                i += 2
        else:
            cur = cur or ""
            cur += c
            i += 1

    flush()
    return tokens


def split_segments(tokens):
    """Split a token list on '|' into pipeline segments."""
    segments = []
    current = []
    for kind, value in tokens:
        if kind == "o" and value == "|":
            segments.append(current)
            current = []
        else:
            current.append((kind, value))
    segments.append(current)
    return segments


def parse_segment(tokens):
    """Turn a segment's tokens into (argv, stdout_redir, stderr_redir).

    Each redir is (filename, mode) or None where mode is 'w' or 'a'.
    """
    argv = []
    stdout_redir = None
    stderr_redir = None
    i = 0
    while i < len(tokens):
        kind, value = tokens[i]
        if kind == "o" and value in REDIR_OPS:
            mode = "a" if value.endswith(">>") else "w"
            fname = tokens[i + 1][1] if i + 1 < len(tokens) else ""
            if value.startswith("2"):
                stderr_redir = (fname, mode)
            else:
                stdout_redir = (fname, mode)
            i += 2
        else:
            argv.append(value)
            i += 1
    return argv, stdout_redir, stderr_redir


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def find_executable(name):
    # On POSIX, only '/' is a path separator; a backslash is a valid filename
    # character, so don't treat it as path-like.
    if "/" in name:
        return name if os.path.isfile(name) and os.access(name, os.X_OK) else None
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        full_path = os.path.join(directory, name)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return None


# ---------------------------------------------------------------------------
# Builtins (single-command, runs in the parent process)
# ---------------------------------------------------------------------------
def run_builtin(argv, out, err, jobs):
    name = argv[0]
    if name == "exit":
        code = 0
        if len(argv) > 1:
            try:
                code = int(argv[1])
            except ValueError:
                code = 0
        sys.exit(code)
    elif name == "echo":
        print(" ".join(argv[1:]), file=out)
    elif name == "pwd":
        print(os.getcwd(), file=out)
    elif name == "type":
        target = argv[1] if len(argv) > 1 else ""
        if target in BUILTINS:
            print(f"{target} is a shell builtin", file=out)
        else:
            path = find_executable(target)
            if path:
                print(f"{target} is {path}", file=out)
            else:
                print(f"{target}: not found", file=out)
    elif name == "cd":
        target = argv[1] if len(argv) > 1 else os.environ.get("HOME", "/")
        if target == "~" or target.startswith("~/"):
            target = os.environ.get("HOME", "/") + target[1:]
        try:
            os.chdir(target)
        except FileNotFoundError:
            print(f"cd: {target}: No such file or directory", file=err)
        except NotADirectoryError:
            print(f"cd: {target}: Not a directory", file=err)
    elif name == "jobs":
        jobs_builtin(jobs, out)


def job_marker(index, total):
    if index == total - 1:
        return "+"
    if index == total - 2:
        return "-"
    return " "


def jobs_builtin(jobs, out):
    """List jobs, reaping completed ones (printing them as Done, then removing)."""
    done = []
    total = len(jobs)
    for index, job in enumerate(jobs):
        marker = job_marker(index, total)
        if job["proc"].poll() is not None:
            print(f"[{job['num']}]{marker}  {'Done':<24}{job['cmd']}", file=out)
            done.append(job)
        else:
            print(f"[{job['num']}]{marker}  {'Running':<24}{job['cmd']} &", file=out)
    for job in done:
        jobs.remove(job)


def reap_before_prompt(jobs):
    """Print Done notices for completed jobs and remove them, before the prompt."""
    done = []
    total = len(jobs)
    for index, job in enumerate(jobs):
        if job["proc"].poll() is not None:
            marker = job_marker(index, total)
            print(f"[{job['num']}]{marker}  {'Done':<24}{job['cmd']}")
            done.append(job)
    for job in done:
        jobs.remove(job)
    sys.stdout.flush()


def next_job_number(jobs):
    if not jobs:
        return 1
    return max(job["num"] for job in jobs) + 1


# ---------------------------------------------------------------------------
# Pipeline execution (uses fork so builtins can run inside a pipeline)
# ---------------------------------------------------------------------------
def apply_child_redirections(stdout_redir, stderr_redir):
    if stdout_redir:
        flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if stdout_redir[1] == "a" else os.O_TRUNC)
        fd = os.open(stdout_redir[0], flags, 0o644)
        os.dup2(fd, 1)
        os.close(fd)
    if stderr_redir:
        flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if stderr_redir[1] == "a" else os.O_TRUNC)
        fd = os.open(stderr_redir[0], flags, 0o644)
        os.dup2(fd, 2)
        os.close(fd)


def run_pipeline(parsed_segments, jobs):
    n = len(parsed_segments)
    pipes = [os.pipe() for _ in range(n - 1)]
    pids = []

    for index, (argv, stdout_redir, stderr_redir) in enumerate(parsed_segments):
        if not argv:
            continue
        pid = os.fork()
        if pid == 0:
            # Child
            if index > 0:
                os.dup2(pipes[index - 1][0], 0)
            if index < n - 1:
                os.dup2(pipes[index][1], 1)
            for r, w in pipes:
                os.close(r)
                os.close(w)
            apply_child_redirections(stdout_redir, stderr_redir)

            if argv[0] in BUILTINS:
                run_builtin(argv, sys.stdout, sys.stderr, jobs)
                sys.stdout.flush()
                os._exit(0)
            else:
                path = find_executable(argv[0])
                if path is None:
                    sys.stderr.write(f"{argv[0]}: command not found\n")
                    os._exit(127)
                try:
                    os.execv(path, argv)
                except OSError:
                    os._exit(126)
        else:
            pids.append(pid)

    for r, w in pipes:
        os.close(r)
        os.close(w)
    for pid in pids:
        os.waitpid(pid, 0)


# ---------------------------------------------------------------------------
# Main REPL
# ---------------------------------------------------------------------------
def main():
    jobs = []  # list of {"num": int, "proc": Popen, "cmd": str}

    while True:
        # Auto-reap completed background jobs before showing each prompt: print
        # their Done line and drop them from the table (bv8).
        reap_before_prompt(jobs)
        sys.stdout.write("$ ")
        sys.stdout.flush()
        try:
            line = input()
        except EOFError:
            break

        if line.strip() == "":
            continue

        tokens = tokenize(line)
        if not tokens:
            continue

        # Trailing & -> background job.
        background = False
        if tokens and tokens[-1] == ("o", "&"):
            background = True
            tokens = tokens[:-1]

        segments = split_segments(tokens)
        parsed = [parse_segment(seg) for seg in segments]

        # Pipeline (two or more segments).
        if len(parsed) > 1:
            run_pipeline(parsed, jobs)
            continue

        argv, stdout_redir, stderr_redir = parsed[0]
        if not argv:
            continue

        out = open(stdout_redir[0], "a" if stdout_redir[1] == "a" else "w") if stdout_redir else None
        err = open(stderr_redir[0], "a" if stderr_redir[1] == "a" else "w") if stderr_redir else None

        try:
            if background:
                path = find_executable(argv[0])
                cmd_text = line.rstrip()
                while cmd_text.endswith("&"):
                    cmd_text = cmd_text[:-1].rstrip()
                if path is not None:
                    proc = subprocess.Popen(
                        argv,
                        executable=path,
                        stdout=out if out else None,
                        stderr=err if err else None,
                    )
                    num = next_job_number(jobs)
                    jobs.append({"num": num, "proc": proc, "cmd": cmd_text})
                    print(f"[{num}] {proc.pid}")
                    sys.stdout.flush()
                else:
                    print(f"{argv[0]}: command not found")
            elif argv[0] in BUILTINS:
                run_builtin(argv, out if out else sys.stdout, err if err else sys.stderr, jobs)
            else:
                path = find_executable(argv[0])
                if path is not None:
                    subprocess.run(
                        argv,
                        executable=path,
                        stdout=out if out else None,
                        stderr=err if err else None,
                    )
                else:
                    print(f"{argv[0]}: command not found")
        finally:
            if out:
                out.close()
            if err:
                err.close()


if __name__ == "__main__":
    main()
