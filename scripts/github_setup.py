"""Use existing Git credential manager authorization, never print/store credentials."""
import json
import os
import subprocess
import urllib.request
import urllib.error


def main():
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    result = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", text=True, capture_output=True, env=env)
    if result.returncode:
        raise SystemExit("NO_EXISTING_GITHUB_CREDENTIAL: please authorize GitHub CLI or Git Credential Manager")
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    token = fields.get("password", "")
    if not token:
        raise SystemExit("NO_EXISTING_GITHUB_CREDENTIAL")
    def api(path, body=None):
        req = urllib.request.Request("https://api.github.com" + path, data=json.dumps(body).encode() if body is not None else None, headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json", "User-Agent": "GEland-project-setup", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    login = api("/user")["login"]
    if login != "tzekang262":
        raise SystemExit("ACCOUNT_MISMATCH: existing Git credentials are not tzekang262")
    try:
        repo = api("/repos/tzekang262/geland-updater")
        print("EXISTING_REPOSITORY", repo["html_url"])
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise SystemExit("GITHUB_API_ACCESS_FAILED: " + str(exc.code))
        repo = api("/user/repos", {"name": "geland-updater", "description": "GEland 繁體中文漢化管理器、授權發布後端與 Windows 免安裝版本", "private": False, "auto_init": False})
        print("CREATED_REPOSITORY", repo["html_url"])


if __name__ == "__main__":
    main()
