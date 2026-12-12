"""Protocol fixture, no real network operations."""

FAKE_GH = r"""
import json, os, sys
from pathlib import Path
store = Path(__file__).parent / 'thread.json'
pages = json.loads(store.read_text())
args = sys.argv[1:]
assert args[args.index("--hostname")+1] == "github.com"
assert all(k not in os.environ for k in ("GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN",
                                          "GITHUB_ENTERPRISE_TOKEN", "GH_DEBUG", "GH_HOST"))
assert "fixture-only-" not in str(args)
if args[:2] == ["auth", "token"]:
    assert "GH_TOKEN" not in os.environ
    login = args[args.index("--user")+1].lower()
    if login == "missing":
        sys.exit("fixture-only-NOT-FOR-LOGS")
    if login == "invalid":
        print("fixture-only-1\nfixture-only-2")
    else:
        print("fixture-only-" + login)
    sys.exit(0)
assert args[0] == "api"
token = os.environ["GH_TOKEN"]
assert token in ("fixture-only-sender", "fixture-only-alex", "fixture-only-wrong")
endpoint = "repos/demo/app/issues/52/comments"
me = {"id": 13, "login": "sender", "type": "User"}
if token == "fixture-only-alex":
    me = {"id": 14, "login": "Alex", "type": "User"}
if "user" in args:
    print(json.dumps(me))
elif "repos/demo/app/issues/52" in args:
    assert args[args.index("--method")+1] == "GET" and not sys.stdin.read()
    print(store.with_name("issue.json").read_text())
elif "--paginate" in args:
    assert endpoint+"?per_page=100" in args and "--slurp" in args
    if pages == "error":
        sys.exit("TOKEN_MUST_NOT_LEAK")
    print(json.dumps(pages))
else:
    assert endpoint in args and "POST" in args
    assert args[args.index("--input")+1] == "-"
    body = json.load(sys.stdin)["body"]
    assert body not in args
    created = {"id": 100+sum(map(len,pages)), "body": body, "user": me,
               "issue_url": "https://api.github.com/repos/demo/app/issues/52"}
    pages[-1].append(created)
    store.write_text(json.dumps(pages))
    print(json.dumps(created))
"""
