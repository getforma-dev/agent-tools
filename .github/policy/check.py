"""Read a proposed commit as data using the policy of the trusted checkout."""
import base64
import hashlib
import io
import json
import pathlib
import re
import subprocess
import sys
import tarfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
GOVERNANCE = {".github/CODEOWNERS", ".github/workflows/plugin-policy.yml", ".github/policy/check.py", ".github/policy/inputs.json"}
MARKET = ".claude-plugin/marketplace.json"
MANIFEST = "plugin/.claude-plugin/plugin.json"
SKILL = "plugin/skills/forma-stack/SKILL.md"
MCP = "plugin/.mcp.json"
FILES = GOVERNANCE | {"README.md", "LICENSE", "plugin/LICENSE", "plugin/README.md", MARKET, MANIFEST, SKILL, MCP}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def reject(message):
    raise ValueError(message)


def public_bytes(url):
    request = urllib.request.Request(url, headers={"User-Agent": "forma-stack-plugin-policy"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def release_pins(version, launcher_hash, read):
    registry = "https://registry.npmjs.org"
    metadata = json.loads(read(f"{registry}/@getforma%2fcli/{version}"))
    if metadata.get("name") != "@getforma/cli" or metadata.get("version") != version:
        reject("The registry did not return the requested CLI release.")
    data = read(f"{registry}/@getforma/cli/-/cli-{version}.tgz")
    integrity = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
    if metadata["dist"]["integrity"] != integrity:
        reject("Registry integrity and the downloaded CLI archive differ.")
    # Publishing a prebuilt tarball can omit npm's gitHead. The framework's
    # release workflow publishes from its matching cli-v tag on main.
    head = metadata.get("gitHead") or json.loads(read(
        f"https://api.github.com/repos/getforma-dev/forma/commits/cli-v{version}"))["sha"]
    if not isinstance(head, str) or not re.fullmatch("[0-9a-f]{40}", head):
        reject("The official CLI release does not identify its source commit.")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        def member(name):
            entry = archive.getmember("package/" + name)
            if not entry.isfile():
                reject("Expected an ordinary file in the CLI archive: " + name)
            return archive.extractfile(entry).read()

        identity = json.loads(member("package.json"))
        if identity.get("name") != "@getforma/cli" or identity.get("version") != version:
            reject("Unexpected package identity inside the CLI archive.")
        return {"cliVersion": version, "sourceCommit": head,
                "tarballSHA256": hashlib.sha256(data).hexdigest(), "mcpSHA256": launcher_hash,
                "skillSHA256": hashlib.sha256(member("skills/forma-stack/SKILL.md")).hexdigest(),
                "licenseSHA256": hashlib.sha256(member("LICENSE")).hexdigest()}


def check(commit, read=public_bytes):
    if not re.fullmatch("[0-9a-f]{40}", commit):
        reject("Expected the full reviewed Git commit hash.")
    pins = json.loads((ROOT / ".github/policy/inputs.json").read_text())
    blobs = {}
    for row in git("ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        if not row:
            continue
        metadata, encoded = row.split(b"\t", 1)
        name = encoded.decode("utf-8")
        mode, kind, oid = metadata.decode("ascii").split()
        if name not in FILES:
            reject("Unapproved repository file: " + ascii(name)[:240])
        if mode != "100644" or kind != "blob":
            reject("Expected an ordinary non-executable file: " + name)
        blobs[name] = oid
    if set(blobs) != FILES:
        reject("Missing expected file(s): " + ", ".join(sorted(FILES - set(blobs))))

    def content(name):
        oid = blobs[name]
        if int(git("cat-file", "-s", oid)) > 65536:
            reject("Unexpectedly large file: " + name)
        return git("cat-file", "blob", oid)

    proposed = json.loads(content(".github/policy/inputs.json"))
    version = proposed["cliVersion"]
    upgrade = version != pins["cliVersion"]
    if upgrade:
        if not isinstance(version, str) or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", version):
            reject("Expected a stable CLI release version.")
        if tuple(map(int, version.split("."))) <= tuple(map(int, pins["cliVersion"].split("."))):
            reject("Expected a newer CLI release.")
        pins = release_pins(version, pins["mcpSHA256"], read)
    for name, key in [(SKILL, "skillSHA256"), (MCP, "mcpSHA256"), ("LICENSE", "licenseSHA256"), ("plugin/LICENSE", "licenseSHA256")]:
        if hashlib.sha256(content(name)).hexdigest() != pins[key]:
            reject("Content differs from the approved CLI archive: " + name)

    if proposed != pins:
        reject("The proposed input record disagrees with the trusted package sources.")
    if not re.fullmatch("[0-9a-f]{64}",proposed["tarballSHA256"]) or not re.fullmatch("[0-9a-f]{40}",proposed["sourceCommit"]):
        reject("Expected a qualified archive digest and full source commit.")
    for name in [MARKET, MANIFEST]:
        trusted = (ROOT / name).read_bytes()
        if upgrade:
            manifest = json.loads(trusted)
            if name == MARKET:
                manifest["plugins"][0]["version"] = version
                manifest["plugins"][0]["source"]["ref"] = "v" + version
            else:
                manifest["version"] = version
            trusted = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
        if content(name) != trusted:
            reject("Plugin or marketplace manifest differs from the trusted manifest: " + name)
    if content(".github/CODEOWNERS").decode() != "* @Victor-Villacis\n":
        reject("All repository files must have the configured owner.")
    if json.loads(content(MCP)) != {"mcpServers":{"forma-stack":{"command":"node","args":["admin/node_modules/@getforma/cli/bin/forma.js","mcp"]}}}:
        reject("Expected the app-local stdio launcher.")
    marketplace = json.loads(content(MARKET))
    plugin = json.loads(content(MANIFEST))
    if set(plugin) != {"name","version","description","author","homepage","repository","license"} or plugin["name"] != "forma-stack" or plugin["version"] != pins["cliVersion"]:
        reject("Expected the release plugin manifest and metadata only.")
    if set(marketplace) != {"name","owner","description","plugins"} or len(marketplace["plugins"]) != 1:
        reject("Expected one marketplace entry.")
    entry = marketplace["plugins"][0]
    expected = {"source":"git-subdir","url":"https://github.com/getforma-dev/agent-tools.git","path":"plugin","ref":"v"+pins["cliVersion"]}
    if set(entry) != {"name","description","version","source"} or entry["name"] != plugin["name"] or entry["version"] != plugin["version"] or entry["source"] != expected:
        reject("Expected a version-tagged source in getforma-dev/agent-tools.")
    print(json.dumps({"commit":commit,"accepted":True,"files":len(blobs),"cliVersion":pins["cliVersion"],"tarballSHA256":pins["tarballSHA256"]}))


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            reject("Usage: check.py FULL_COMMIT")
        check(sys.argv[1])
    except (OSError, UnicodeError, ValueError, KeyError, tarfile.TarError, subprocess.CalledProcessError) as error:
        print("Plugin file policy: " + str(error), file=sys.stderr)
        sys.exit(1)

