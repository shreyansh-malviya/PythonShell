import sys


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
            if command[5:] in builtin_commands:
                print(command[5:]+" is a shell builtin")
            else:
                print(f"{command[5:]}: not found")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()
