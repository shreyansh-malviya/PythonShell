import sys


def main():
    # TODO: Uncomment the code below to pass the first stage
    while True:
        sys.stdout.write("$ ")
        command = input()
        # print(command[:4])
        if command == "exit":
            break
        if command[:4] == "echo":
            print(command[5:])
        builtin_commands = ["exit", "echo", "type"]
        if command[:4] == "type":
            if command[5:] in builtin_commands:
                print(command[5:]+" is a shell builtin")
            else:
                print(f"{command[5:]}: command not found")
        else:
            print(f"{command}: command not found")


if __name__ == "__main__":
    main()
