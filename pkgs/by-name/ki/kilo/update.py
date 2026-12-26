#!/usr/bin/env nix-shell
#!nix-shell -i python3 -p python3 nix-update

from subprocess import run, check_output, STDOUT, PIPE
from os import getenv
import platform
import re

SYSTEMS = [
    {"double": "x86_64-linux", "cpu": "x64", "os": "linux"},
    {"double": "aarch64-linux", "cpu": "arm64", "os": "linux"},
    {"double": "aarch64-darwin", "cpu": "arm64", "os": "darwin"}
]

def main():
    currentVersion = check_output("nix eval --raw --file . kilo.version", shell=True).decode('ASCII');
    print(f"Current version: {currentVersion}")

    print("Finding new version with nix-update")
    run(["nix-update", "kilo"]);

    latestVersion = check_output("nix eval --raw --file . kilo.version", shell=True).decode('ASCII');
    print(f"Latest version: {latestVersion}")

    if latestVersion == getenv("UPDATE_NIX_OLD_VERSION"):
        print("No updates found")
        exit(1)

    os = platform.system().lower()
    match platform.machine():
        case "x86_64":
            npm_arch = "x64"
        case "aarch64":
            npm_arch = "arm64"
        case _:
            print("Invalid system architecture")
            exit(1)

    for system in SYSTEMS:
        print(system);

        evalCommand = f'''
            nix build --impure --expr '
                let
                    pkgs = import ./default.nix {{ system = "x86_64-linux"; }};
                    lib = pkgs.lib;
                in
                pkgs.kilo.node_modules.overrideAttrs (old: {{
                    outputHash = lib.fakeHash;
                    buildPhase = builtins.replaceStrings
                        [ "--cpu=\\"{npm_arch}\\"" "--os=\\"{os}\\"" ]
                        [ "--cpu=\\"{system["cpu"]}\\"" "--os=\\"{system["os"]}\\"" ]
                        old.buildPhase;
                }})'
            '''

        print(evalCommand)

        output = run(evalCommand, shell=True, stdout=PIPE, stderr=STDOUT).stdout.decode('ASCII')
        print(output)

        matches = re.findall(r"got: +(sha256-[A-z0-9/=+]+)", output)
        new_hash = matches[0]
        print(f"New hash: {new_hash}")
        system["hash"] = new_hash

    print("Updating hashes in package.nix")
    with open("pkgs/by-name/ki/kilo/package.nix", "r+", encoding="utf-8") as f:
        content = f.read()
        for system in SYSTEMS:
            print(f"{system["double"]} = {system["hash"]}")
            search = fr'{system["double"]} = "sha256-[A-z0-9/=+]+";'
            replace = f"{system["double"]} = \"{system["hash"]}\";"
            content = re.sub(search, replace, content, count=1)
        f.seek(0)
        f.write(content)
        f.truncate()
    print("Done")


if __name__ == "__main__":
    main()