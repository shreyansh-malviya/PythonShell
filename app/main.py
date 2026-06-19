import sys
import os
import re
import subprocess

def main():
    while True:
        sys.stdout.write("$ ")
        sys.stdout.flush()
        try:
            command = input()
        except EOFError:
            break
        builtin_commands = ["exit", "echo", "type", "pwd", "cd"]

        # Parse a trailing stdout redirection: `> file` or `1> file`
        redirect_file = None
        m = re.search(r'\s1?>\s*(\S+)\s*$', command)
        if m:
            redirect_file = m.group(1)
            command = command[:m.start()]

        out = open(redirect_file, "w") if redirect_file else None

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
                    subprocess.run([cmd] + args, executable=full_path,
                                   stdout=out if out else None)
                    found = True
                    break
            if not found:
                print(f"{command}: command not found")

        if out:
            out.close()


if __name__ == "__main__":
    main()
