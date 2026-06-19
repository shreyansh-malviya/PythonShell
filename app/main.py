import sys
import os
import re
import subprocess

def main():
    jobs = []  # list of (job_number, Popen, command_text)
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()
        try:
            command = input()
        except EOFError:
            break
        builtin_commands = ["exit", "echo", "type", "pwd", "cd", "jobs"]

        # Detect a trailing `&` -> run the command in the background.
        background = False
        if command.rstrip().endswith("&"):
            background = True
            command = command.rstrip()[:-1].rstrip()

        # Parse trailing redirections. fd: ""/"1" -> stdout, "2" -> stderr.
        # operator: ">" truncates, ">>" appends.
        stdout_redir = None  # (filename, mode)
        stderr_redir = None
        while True:
            m = re.search(r'\s(\d?)(>>?)\s*(\S+)\s*$', command)
            if not m:
                break
            fd, op, fname = m.group(1), m.group(2), m.group(3)
            mode = "a" if op == ">>" else "w"
            if fd == "2":
                stderr_redir = (fname, mode)
            else:  # "" or "1" -> stdout
                stdout_redir = (fname, mode)
            command = command[:m.start()]

        out = open(stdout_redir[0], stdout_redir[1]) if stdout_redir else None
        err = open(stderr_redir[0], stderr_redir[1]) if stderr_redir else None

        def emit(text):
            print(text, file=out if out else sys.stdout)

        parts = command.split()
        if command == "exit":
            break
        elif command[:4] == "echo":
            emit(command[5:])
        elif command[:4] == "type":
            if command[5:] in builtin_commands:
                emit(command[5:] + " is a shell builtin")
            else:
                cmd = command[5:]
                path_dirs = os.environ.get("PATH", "").split(os.pathsep)
                found = False
                for directory in path_dirs:
                    full_path = os.path.join(directory, cmd)
                    if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                        emit(f"{cmd} is {full_path}")
                        found = True
                        break
                if not found:
                    emit(f"{cmd}: not found")
        elif command == "pwd":
            emit(os.getcwd())
        elif parts and parts[0] == "jobs":
            running = [j for j in jobs if j[1].poll() is None]
            for i, (job_number, proc, cmd_text) in enumerate(running):
                # Most recent job gets `+`, the one before it `-`, others ` `.
                if i == len(running) - 1:
                    marker = "+"
                elif i == len(running) - 2:
                    marker = "-"
                else:
                    marker = " "
                emit(f"[{job_number}]{marker}  {'Running':<24}{cmd_text} &")
        elif parts and parts[0] == "cd":
            target = parts[1] if len(parts) > 1 else os.environ.get("HOME", "/")
            if target == "~":
                target = os.environ.get("HOME", "/")
            try:
                os.chdir(target)
            except FileNotFoundError:
                print(f"cd: {target}: No such file or directory")
        elif parts:
            cmd = parts[0]
            args = parts[1:]
            path_dirs = os.environ.get("PATH", "").split(os.pathsep)
            found = False
            for directory in path_dirs:
                full_path = os.path.join(directory, cmd)
                if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
                    if background:
                        proc = subprocess.Popen(
                            [cmd] + args, executable=full_path,
                            stdout=out if out else None,
                            stderr=err if err else None)
                        job_number = len(jobs) + 1
                        jobs.append((job_number, proc, command))
                        print(f"[{job_number}] {proc.pid}")
                    else:
                        subprocess.run([cmd] + args, executable=full_path,
                                       stdout=out if out else None,
                                       stderr=err if err else None)
                    found = True
                    break
            if not found:
                print(f"{command}: command not found")

        if out:
            out.close()
        if err:
            err.close()


if __name__ == "__main__":
    main()
