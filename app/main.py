import sys
import os


def find_executable(name):
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        full_path = os.path.join(directory, name)
        if os.path.isfile(full_path) and os.access(full_path, os.X_OK):
            return full_path
    return None


def main():
    while True:
        sys.stdout.write("$ ")
        try:
            command = input()
        except EOFError:
            break
        builtin_commands = ["exit", "echo", "type"]
        # print(command[:4])
        if command == "exit":
            break
        elif command[:4] == "echo":
            print(command[5:])
        elif command[:4] == "type":
            target = command[5:]
            if target in builtin_commands:
                print(f"{target} is a shell builtin")
            else:
                path = find_executable(target)
                if path:
                    print(f"{target} is {path}")
                else:
                    print(f"{target}: not found")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()
