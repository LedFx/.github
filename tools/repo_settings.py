#!/usr/bin/env python3
"""Compare LedFx's release repositories with settings/pypi-repositories.json.

    python3 tools/repo_settings.py                      show what differs
    python3 tools/repo_settings.py samplerate-ledfx     only this repository
    python3 tools/repo_settings.py --apply NAME...      and set it right

Needs the gh command, logged in as an admin of the organization. It never
deletes anything: a ruleset, an environment or a secret that the standard
doesn't know is reported, and stays.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

OWNER = "LedFx"
STANDARD = Path(__file__).resolve().parents[1] / "settings" / "pypi-repositories.json"
ADMIN_ROLE = 5
AUTOMATION_APP = 5104025
GITHUB_ACTIONS_APP = 15368


def gh(method: str, path: str, body: object = None, missing_ok: bool = False) -> Any:
    command = ["gh", "api", "-X", method, path]
    if body is not None:
        command += ["--input", "-"]
    result = subprocess.run(
        command,
        input=None if body is None else json.dumps(body),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        if missing_ok and "HTTP 404" in result.stderr:
            return None
        raise SystemExit(f"{method} {path}: {result.stderr.strip()}")
    return json.loads(result.stdout) if result.stdout.strip() else {}


def wanted(standard: dict[str, Any], own: dict[str, Any]) -> dict[str, Any]:
    """The standard, with a repository's own values in place of the standard's."""
    merged = dict(standard)
    for part, value in own.items():
        if isinstance(value, dict):
            merged[part] = {**standard[part], **value}
        else:
            merged[part] = value
    return merged


def differences(want: Any, have: Any, where: str = "") -> list[str]:
    """Where "have" lacks what is wanted. More than is wanted is no difference."""
    if isinstance(want, dict):
        have = have if isinstance(have, dict) else {}
        return [
            line
            for key, value in want.items()
            for line in differences(value, have.get(key), f"{where}.{key}".lstrip("."))
        ]
    if isinstance(want, list) and isinstance(have, list):
        same = sorted(map(json.dumps, want)) == sorted(map(json.dumps, have))
    else:
        same = want == have
    return [] if same else [f"{where}: {json.dumps(have)}, wanted {json.dumps(want)}"]


def bypass_actor(text: str) -> dict[str, object]:
    who, mode = text.split(":")
    if who == "admin":
        return {
            "actor_id": ADMIN_ROLE,
            "actor_type": "RepositoryRole",
            "bypass_mode": mode,
        }
    if who == "ledfx-automation":
        return {
            "actor_id": AUTOMATION_APP,
            "actor_type": "Integration",
            "bypass_mode": mode,
        }
    raise ValueError(f"unknown bypass actor {who}")


def ruleset_body(want: dict[str, Any]) -> dict[str, Any]:
    """A ruleset as GitHub's API takes it."""
    rules = []
    for rule in want["rules"]:
        if rule["type"] == "required_status_checks":
            checks = [
                {"context": name, "integration_id": GITHUB_ACTIONS_APP}
                for name in rule["checks"]
            ]
            parameters = {
                "strict_required_status_checks_policy": False,
                "do_not_enforce_on_create": False,
                "required_status_checks": checks,
            }
            rules.append({"type": rule["type"], "parameters": parameters})
        else:
            rules.append(rule)
    return {
        "name": want["name"],
        "target": want["target"],
        "enforcement": "active",
        "conditions": {"ref_name": {"include": want["include"], "exclude": []}},
        "bypass_actors": [bypass_actor(text) for text in want["bypass"]],
        "rules": rules,
    }


def ruleset_differences(want: dict[str, Any], have: dict[str, Any] | None) -> list[str]:
    where = f"ruleset {want['name']!r}"
    if have is None:
        return [f"{where}: missing"]
    body = ruleset_body(want)
    have_rules = {rule["type"]: rule.get("parameters") for rule in have["rules"]}
    lines = differences(
        {
            key: body[key]
            for key in ("target", "enforcement", "conditions", "bypass_actors")
        },
        have,
        where,
    )
    want_types = [rule["type"] for rule in body["rules"]]
    lines += differences(want_types, list(have_rules), f"{where} rules")
    for rule in body["rules"]:
        if "parameters" in rule and have_rules.get(rule["type"]) is not None:
            lines += differences(
                rule["parameters"], have_rules[rule["type"]], f"{where} {rule['type']}"
            )
    return lines


class Repository:
    def __init__(self, name: str, want: dict[str, Any]) -> None:
        self.name = name
        self.path = f"repos/{OWNER}/{name}"
        self.want = want

    def check(self) -> list[str]:
        repository = gh("GET", self.path)
        lines = differences(self.want["repository"], repository, "repository")
        lines += differences(
            self.want["security"], self.security(repository), "security"
        )
        lines += differences(self.want["actions"], self.actions(), "actions")
        if self.want["environment"]:
            lines += differences(
                self.want["environment"], self.environment(), "environment"
            )
        if self.want["rulesets"] != "own":
            have = self.rulesets()
            for want in self.want["rulesets"]:
                lines += ruleset_differences(want, have.pop(want["name"], None))
            lines += [f"ruleset {name!r}: not in the standard" for name in have]
        secrets = gh("GET", f"{self.path}/actions/secrets")["secrets"]
        lines += [
            f"secret {secret['name']}: a PyPI token, but publishing needs none"
            for secret in secrets
            if "PYPI" in secret["name"] and "SENTRY" not in secret["name"]
        ]
        return lines

    def security(self, repository: dict[str, Any]) -> dict[str, bool]:
        analysis = repository.get("security_and_analysis") or {}
        alerts = gh("GET", f"{self.path}/vulnerability-alerts", missing_ok=True)
        return {
            "secret_scanning": analysis["secret_scanning"]["status"] == "enabled",
            "secret_scanning_push_protection": analysis[
                "secret_scanning_push_protection"
            ]["status"]
            == "enabled",
            "vulnerability_alerts": alerts is not None,
            "dependabot_security_updates": gh(
                "GET", f"{self.path}/automated-security-fixes"
            )["enabled"],
            "private_vulnerability_reporting": gh(
                "GET", f"{self.path}/private-vulnerability-reporting"
            )["enabled"],
            "immutable_releases": gh("GET", f"{self.path}/immutable-releases")[
                "enabled"
            ],
            "code_scanning": gh("GET", f"{self.path}/code-scanning/default-setup")[
                "state"
            ]
            == "configured",
        }

    def actions(self) -> dict[str, Any]:
        fork = gh(
            "GET", f"{self.path}/actions/permissions/fork-pr-contributor-approval"
        )
        return {
            **gh("GET", f"{self.path}/actions/permissions/workflow"),
            "fork_approval_policy": fork["approval_policy"],
        }

    def environment(self) -> dict[str, Any]:
        path = f"{self.path}/environments/{self.want['environment']['name']}"
        found = gh("GET", path, missing_ok=True)
        if found is None:
            return {}
        reviewers = [
            reviewer["reviewer"]["login"]
            for rule in found["protection_rules"]
            if rule["type"] == "required_reviewers"
            for reviewer in rule["reviewers"]
        ]
        tags: list[str] = []
        if (found["deployment_branch_policy"] or {}).get("custom_branch_policies"):
            policies = gh("GET", f"{path}/deployment-branch-policies")[
                "branch_policies"
            ]
            tags = [
                policy["name"]
                if policy["type"] == "tag"
                else f"branch {policy['name']}"
                for policy in policies
            ]
        return {"name": found["name"], "reviewers": reviewers, "tags": tags}

    def rulesets(self) -> dict[str, dict[str, Any]]:
        listed = gh("GET", f"{self.path}/rulesets")
        return {
            item["name"]: gh("GET", f"{self.path}/rulesets/{item['id']}")
            for item in listed
        }

    def apply(self) -> None:
        gh("PATCH", self.path, self.want["repository"])
        self.apply_security(self.want["security"])
        actions = dict(self.want["actions"])
        policy = {"approval_policy": actions.pop("fork_approval_policy")}
        gh(
            "PUT",
            f"{self.path}/actions/permissions/fork-pr-contributor-approval",
            policy,
        )
        gh("PUT", f"{self.path}/actions/permissions/workflow", actions)
        if self.want["environment"]:
            self.apply_environment(self.want["environment"])
        if self.want["rulesets"] != "own":
            have = self.rulesets()
            for want in self.want["rulesets"]:
                if want["name"] in have:
                    path = f"{self.path}/rulesets/{have[want['name']]['id']}"
                    gh("PUT", path, ruleset_body(want))
                else:
                    gh("POST", f"{self.path}/rulesets", ruleset_body(want))

    def apply_security(self, want: dict[str, bool]) -> None:
        analysis = {
            name: {"status": "enabled" if want[name] else "disabled"}
            for name in ("secret_scanning", "secret_scanning_push_protection")
        }
        gh("PATCH", self.path, {"security_and_analysis": analysis})
        for name, path in {
            "vulnerability_alerts": "vulnerability-alerts",
            "dependabot_security_updates": "automated-security-fixes",
            "private_vulnerability_reporting": "private-vulnerability-reporting",
            "immutable_releases": "immutable-releases",
        }.items():
            gh("PUT" if want[name] else "DELETE", f"{self.path}/{path}")
        state = "configured" if want["code_scanning"] else "not-configured"
        gh("PATCH", f"{self.path}/code-scanning/default-setup", {"state": state})

    def apply_environment(self, want: dict[str, Any]) -> None:
        path = f"{self.path}/environments/{want['name']}"
        reviewers = [
            {"type": "User", "id": gh("GET", f"users/{login}")["id"]}
            for login in want["reviewers"]
        ]
        policy = {"protected_branches": False, "custom_branch_policies": True}
        gh("PUT", path, {"reviewers": reviewers, "deployment_branch_policy": policy})
        have = self.environment()["tags"]
        for tag in want["tags"]:
            if tag not in have:
                body = {"name": tag, "type": "tag"}
                gh("POST", f"{path}/deployment-branch-policies", body)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", metavar="NAME")
    parser.add_argument("--apply", action="store_true")
    arguments = parser.parse_args()
    config = json.loads(STANDARD.read_text())
    known = config["repositories"]
    unknown = set(arguments.names) - set(known)
    if unknown:
        parser.error(f"not in {STANDARD.name}: {', '.join(sorted(unknown))}")
    if arguments.apply and not arguments.names:
        parser.error("--apply needs the names of the repositories")
    different = False
    for name in arguments.names or known:
        repository = Repository(name, wanted(config["standard"], known[name]))
        if arguments.apply:
            repository.apply()
        lines = repository.check()
        different = different or bool(lines)
        print(f"{name}: {'as wanted' if not lines else ''}".rstrip())
        for line in lines:
            print(f"  {line}")
    return int(different)


if __name__ == "__main__":
    sys.exit(main())
