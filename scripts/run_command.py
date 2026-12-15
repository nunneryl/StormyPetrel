"""`/run` on a pull request: start a READ-ONLY sw1-raycast run (or swell-video) on that PR's head branch.

Run by .github/workflows/pr-run-command.yml on issue_comment. A comment on a pull request
whose first line is, for example,

    /run star-preview baseline=main
    /run node-preview spots=a,b=41120
    /run period-preview --dry-run

dispatches sw1-raycast on the PR's head branch with those inputs, using the job's own
GITHUB_TOKEN (workflow_dispatch is the one event a GITHUB_TOKEN may start). It then replies on
the PR with the run's number and link. Only the first line is read, so a footer below it is
ignored.

WHO. Only a comment whose author_association is OWNER is obeyed. Anyone else is ignored
silently: no reply, no reaction, nothing dispatched (the repository is public).

WHAT. Only the read-only modes in ALLOWED_MODES. full (which commits a branch), the forecast
pipeline, retention and every mode that writes to Supabase are refused, as is any mode not
listed: a mode added to sw1-raycast later is refused until it is added here on purpose. Only the
inputs in ALLOWED_KEYS pass, and each value must match VALUE_RE.

swell-video starts its own workflow (.github/workflows/swell-video.yml, MODE_WORKFLOWS) with its own
inputs: one of area=, region=, state= or spot= (a slug) and start=YYYY-MM-DD, for example
`/run swell-video area=monmouth-county start=2026-12-19` or `/run swell-video region=socal start=2026-12-19`.

--dry-run (or dry-run) anywhere after the mode replies with what WOULD be dispatched and
dispatches nothing.

Stdlib only: it runs from the default branch's checkout, before anything is installed.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

WORKFLOW = "sw1-raycast.yml"
# Modes that start their own workflow, not sw1-raycast, with their own inputs (no `mode` input).
MODE_WORKFLOWS = {"swell-video": "swell-video.yml"}
MODE_KEYS = {"swell-video": {"area": "area", "region": "region", "state": "state", "spot": "spot", "start": "start"}}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# The read-only modes of sw1-raycast that /run may start. Each writes nothing but its job log
# and artifact (the Supabase ones SELECT only). NOT here, on purpose: full (commits a review
# branch), and any mode not yet reviewed for this list.
ALLOWED_MODES = ("star-preview", "node-preview", "period-preview", "tide-preview",
                 "validate", "nwps-cells", "best-months", "face-validation", "face-swell",
                 "yardstick", "swell-video")

# Comment key -> sw1-raycast input. The full-only inputs (workers, then_enrich, then_preview)
# are not here, so they are refused.
ALLOWED_KEYS = {
    "baseline": "baseline_ref", "baseline_ref": "baseline_ref",
    "arcs": "arcs_ref", "arcs_ref": "arcs_ref",
    "spots": "spots",
    "tide_modes": "tide_modes",
    "debug_blockers": "debug_blockers",
    "sweep_mainland_solid": "sweep_mainland_solid",
}
BOOLEAN_INPUTS = {"debug_blockers", "sweep_mainland_solid"}
# Slugs, refs, comma lists, buoy ids and damp:K. No spaces, quotes, `$` or backticks.
VALUE_RE = re.compile(r"^[A-Za-z0-9._,:=/+-]{1,300}$")
DRY_RUN_TOKENS = {"--dry-run", "dry-run"}
OWNER = "OWNER"


class Rejected(Exception):
    """The comment is a /run command that will not be obeyed; str() is the reason."""


@dataclass
class Command:
    mode: str
    inputs: dict = field(default_factory=dict)
    dry_run: bool = False

    @property
    def workflow(self):
        return MODE_WORKFLOWS.get(self.mode, WORKFLOW)


def first_line(body):
    for line in (body or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def is_run_command(body):
    """True when the comment's first non-blank line is a /run command (a bare `/run` too)."""
    line = first_line(body)
    return line == "/run" or line.startswith("/run ") or line.startswith("/run\t")


def is_owner(author_association):
    return author_association == OWNER


def parse(body):
    """The Command in *body*'s first line, or Rejected with the reason."""
    if not is_run_command(body):
        raise Rejected("not a /run command")
    tokens = first_line(body).split()[1:]
    dry_run = any(t in DRY_RUN_TOKENS for t in tokens)
    tokens = [t for t in tokens if t not in DRY_RUN_TOKENS]
    if not tokens:
        raise Rejected(f"no mode given; allowed: {', '.join(ALLOWED_MODES)}")
    mode, rest = tokens[0], tokens[1:]
    if mode not in ALLOWED_MODES:
        raise Rejected(f"mode `{mode}` is not allowed from a comment; allowed: "
                       f"{', '.join(ALLOWED_MODES)} (the full pipeline, retention and anything "
                       "that writes stay manual)")
    keys = MODE_KEYS.get(mode, ALLOWED_KEYS)
    inputs = {} if mode in MODE_WORKFLOWS else {"mode": mode}
    for tok in rest:
        key, sep, value = tok.partition("=")          # the FIRST `=`: spots=a,b=41120
        if not sep or not key:
            raise Rejected(f"`{tok}` is not key=value")
        name = keys.get(key)
        if name is None:
            raise Rejected(f"input `{key}` is not allowed; allowed: "
                           f"{', '.join(sorted(set(keys)))}")
        if name in inputs:
            raise Rejected(f"input `{name}` given twice")
        if not VALUE_RE.match(value):
            raise Rejected(f"value for `{key}` has characters /run does not pass on")
        if name in BOOLEAN_INPUTS:
            if value.lower() not in ("true", "false"):
                raise Rejected(f"`{key}` must be true or false")
            value = value.lower()
        inputs[name] = value
    if mode == "swell-video":
        # one of area=, region=, state= or spot=, a slug; and start=, a date
        given = [k for k in ("area", "region", "state", "spot") if k in inputs]
        if len(given) != 1:
            raise Rejected("swell-video takes one of area=, region=, state= or spot=, and start=YYYY-MM-DD")
        if not SLUG_RE.match(inputs[given[0]]):
            raise Rejected("area=, region=, state= or spot= must be a slug, as in /region/<slug> or /spot/<slug>")
        if not DATE_RE.match(inputs.get("start", "")):
            raise Rejected("swell-video needs start=YYYY-MM-DD")
    return Command(mode=mode, inputs=inputs, dry_run=dry_run)


def describe(cmd):
    return " ".join(f"{k}={v}" for k, v in cmd.inputs.items())


# --------------------------------------------------------------------------- #
# GitHub                                                                       #
# --------------------------------------------------------------------------- #

class Api:
    def __init__(self, token, base="https://api.github.com"):
        self.token, self.base = token, base

    def call(self, method, path, body=None):
        """(status, parsed JSON or None). Raises urllib.error.HTTPError on 4xx/5xx."""
        req = urllib.request.Request(
            self.base + path, method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.token}",
                     "Accept": "application/vnd.github+json",
                     "X-GitHub-Api-Version": "2022-11-28",
                     "User-Agent": "stormypetrel-run-command"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)


def dispatch(api, repo, ref, inputs, *, now=time.time, sleep=time.sleep, wait_s=90,
             workflow=WORKFLOW):
    """Dispatch *workflow* (sw1-raycast unless the mode has its own) on *ref* and return the run
    (dict with run_number, html_url).

    Asks GitHub for the run's details in the dispatch response; where that is not offered,
    finds the run by listing the workflow's workflow_dispatch runs on *ref* created since."""
    t0 = now() - 5
    path = f"/repos/{repo}/actions/workflows/{workflow}/dispatches"
    try:
        _, data = api.call("POST", path, {"ref": ref, "inputs": inputs,
                                          "return_run_details": True})
    except urllib.error.HTTPError as e:
        if e.code != 422:
            raise
        _, data = api.call("POST", path, {"ref": ref, "inputs": inputs})
    # The run the dispatch names can 404 for a few seconds before GitHub serves it (2026-12-01,
    # #386: the /run job crashed there after starting run 98, and never replied). Retry it, then
    # fall back to the listing below; a lookup that fails never undoes or hides the dispatch.
    run_id = (data or {}).get("workflow_run_id")
    deadline = now() + wait_s
    if run_id:
        while True:
            try:
                return api.call("GET", f"/repos/{repo}/actions/runs/{run_id}")[1]
            except urllib.error.HTTPError as e:
                if e.code != 404 or now() > deadline:
                    break
            sleep(5)
    while True:
        try:
            _, runs = api.call("GET", f"/repos/{repo}/actions/workflows/{workflow}/runs"
                                      f"?event=workflow_dispatch&branch={ref}&per_page=10")
        except urllib.error.HTTPError:
            runs = None
        mine = [r for r in (runs or {}).get("workflow_runs", [])
                if _epoch(r.get("created_at")) >= t0
                and (r.get("triggering_actor") or {}).get("login") == "github-actions[bot]"]
        if mine:
            return max(mine, key=lambda r: r["run_number"])
        if now() > deadline:
            return None
        sleep(5)


def _epoch(iso):
    import datetime as dt
    try:
        return dt.datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=dt.timezone.utc).timestamp()
    except (TypeError, ValueError):
        return 0.0


def handle(event, api, repo, *, dispatcher=dispatch):
    """Act on one issue_comment event. Returns what was done, for the log and the tests:
    ("ignored", why) | ("rejected", reason) | ("dry-run", text) | ("dispatched", text)."""
    issue, comment = event.get("issue") or {}, event.get("comment") or {}
    if not issue.get("pull_request"):
        return ("ignored", "not a pull request")
    if event.get("action") != "created":
        return ("ignored", "comment not newly created")
    body = comment.get("body") or ""
    if not is_run_command(body):
        return ("ignored", "not a /run command")
    n, cid = issue["number"], comment["id"]

    def reply(text):
        api.call("POST", f"/repos/{repo}/issues/{n}/comments", {"body": text})

    def react(content):
        api.call("POST", f"/repos/{repo}/issues/comments/{cid}/reactions", {"content": content})

    def reject(reason):
        react("-1")
        reply(f"`/run` refused: {reason}.")
        return ("rejected", reason)

    # Not the owner: no reply and no reaction. The repository is public, and an answer to anyone
    # who types /run would let them make the bot post on any PR (decided 2026-12-01).
    if not is_owner(comment.get("author_association")):
        return ("ignored", f"not the owner (author_association {comment.get('author_association')})")
    try:
        cmd = parse(body)
    except Rejected as e:
        return reject(str(e))
    pr = api.call("GET", f"/repos/{repo}/pulls/{n}")[1]
    if pr.get("state") != "open":
        return reject("the pull request is not open")
    head = pr.get("head") or {}
    if (head.get("repo") or {}).get("full_name") != repo:
        return reject("the head branch is not in this repository")
    ref = head["ref"]
    wf = cmd.workflow
    name = wf.removesuffix(".yml")
    if cmd.dry_run:
        text = (f"Dry run: would dispatch `{wf}` on `{ref}` with `{describe(cmd)}`. "
                "Nothing was started.")
        react("eyes")
        reply(text)
        return ("dry-run", text)
    run = (dispatcher(api, repo, ref, cmd.inputs) if wf == WORKFLOW
           else dispatcher(api, repo, ref, cmd.inputs, workflow=wf))
    react("rocket")
    if run and run.get("run_number") and run.get("html_url"):
        text = (f"Started {name} run {run['run_number']} on `{ref}` with "
                f"`{describe(cmd)}`: {run['html_url']}")
    else:
        text = (f"Dispatched {name} on `{ref}` with `{describe(cmd)}`; its run number was not "
                f"readable within 90 s: https://github.com/{repo}/actions/workflows/{wf}")
    reply(text)
    return ("dispatched", text)


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    api = Api(os.environ["GITHUB_TOKEN"], os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    what, text = handle(event, api, os.environ["GITHUB_REPOSITORY"])
    print(f"{what}: {text}")


if __name__ == "__main__":
    sys.exit(main())
