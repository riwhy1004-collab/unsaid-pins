#!/usr/bin/env python3
"""Schedule the next week of pre-made UNSAID pins on Pinterest through the Buffer API.

Pins and their captions live in pins/ (pins/plan.json). Card artwork is NOT in this repo.
Each pin dated D (US Eastern) is scheduled for 20:30 ET on D = 01:30 UTC on D+1 (10:30 KST).
Already-scheduled pins are recorded in published.json so a re-run never double-posts.

Env: BUFFER_API_KEY, BUFFER_CHANNEL_ID, PINTEREST_BOARD_ID, IMAGE_BASE_URL
Usage: python publish.py [--days 8] [--dry-run]
"""
import json, os, sys, datetime as dt, urllib.request, urllib.error

API = "https://api.buffer.com"
HERE = os.path.dirname(os.path.abspath(__file__))
MUTATION = """
mutation CreatePin($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def gql(query, variables):
    req = urllib.request.Request(API, data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"Authorization": f"Bearer {os.environ['BUFFER_API_KEY']}",
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"errors": [f"HTTP {e.code}: {e.read().decode()[:500]}"]}


def due(date_str):
    d = dt.date.fromisoformat(date_str) + dt.timedelta(days=1)
    return f"{d.isoformat()}T01:30:00.000Z"


def main():
    dry = "--dry-run" in sys.argv
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 8
    plan = json.load(open(os.path.join(HERE, "pins", "plan.json")))
    pub_path = os.path.join(HERE, "published.json")
    published = json.load(open(pub_path)) if os.path.exists(pub_path) else {}
    now = dt.datetime.now(dt.timezone.utc)
    last = (now + dt.timedelta(days=days)).isoformat()
    todo = [p for p in plan if p["date"] not in published
            and dt.datetime.fromisoformat(due(p["date"]).replace("Z", "+00:00")) > now + dt.timedelta(minutes=30)
            and due(p["date"]) <= last]
    left = [p for p in plan if p["date"] not in published and due(p["date"]) > now.isoformat()]
    print(f"{len(todo)} pins to schedule now, {len(left)} unscheduled pins left in stock")
    base = os.environ.get("IMAGE_BASE_URL", "").rstrip("/")
    failed = False
    for p in todo:
        inp = {
            "text": p["description"],
            "channelId": os.environ.get("BUFFER_CHANNEL_ID", "DRY"),
            "schedulingType": "automatic",
            "mode": "customScheduled",
            "dueAt": due(p["date"]),
            "assets": [{"image": {"url": f"{base}/{p['image']}", "metadata": {"altText": p["title"]}}}],
            "metadata": {"pinterest": {"boardServiceId": os.environ.get("PINTEREST_BOARD_ID", "DRY"),
                                       "title": p["title"], "url": p["link"]}},
        }
        if dry:
            print("DRY", p["date"], p["kind"], inp["dueAt"], inp["assets"][0]["image"]["url"]); continue
        res = gql(MUTATION, {"input": inp})
        out = (res.get("data") or {}).get("createPost") or {}
        if "post" in out:
            published[p["date"]] = {"post_id": out["post"]["id"], "dueAt": out["post"]["dueAt"], "kind": p["kind"]}
            print(p["date"], p["kind"], "OK", out["post"]["id"])
        else:
            failed = True
            print(p["date"], p["kind"], "FAIL", out.get("message") or res.get("errors"))
    if not dry:
        json.dump(published, open(pub_path, "w"), indent=2, sort_keys=True)
    if len(left) - len(todo) < 14:
        print("::warning::Fewer than 2 weeks of pins left in stock. Ask Claude to generate more.")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
