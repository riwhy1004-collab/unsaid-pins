#!/usr/bin/env python3
"""Schedule the next week of pre-made UNSAID pins on Pinterest through the Buffer API.

Pins and their captions live in pins/ (pins/plan.json). Card artwork is NOT in this repo.
Each pin dated D (US Eastern) is scheduled for 20:30 ET on D = 01:30 UTC on D+1 (10:30 KST).
Already-scheduled pins are recorded in published.json so a re-run never double-posts.

Env: BUFFER_API_KEY, BUFFER_CHANNEL_ID, PINTEREST_BOARD_ID, IMAGE_BASE_URL
Entries may carry their own "id" (default: date) and "due" (UTC ISO time) for extra daily slots.
Buffer's free plan allows only 10 scheduled posts per channel, so the script never goes over
MAX_SCHEDULED (default 10) and stops quietly when Buffer reports the limit.

Usage: python publish.py [--days 3] [--dry-run]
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


# Keyword boards on the UNSAID Pinterest account (created 2026-12-18). Pins go to the board that
# matches their title's search phrase; anything else stays on the default board (PINTEREST_BOARD_ID).
BOARDS = [
    ("281545482894425699", ("breakup", "ex quotes", "heartbreak", "moving on")),          # Breakup & Ex Quotes
    ("281545482894425697", ("unsent text", "situationship", "mixed feelings", "unspoken")),  # Unsent Text Messages
    ("281545482894425698", ("love message", "love quotes", "crush", "romantic", "feelings", "missing")),  # Love Quotes for Him
]


def board_for(p):
    t = p.get("title", "").split(":")[0].lower()
    if p.get("kind") in ("pick_row", "pick_a_pile", "book"):
        return None
    for board, words in BOARDS:
        if any(w in t for w in words):
            return board
    return None


def key(p):
    return p.get("id") or p["date"]


def due_of(p):
    return p.get("due") or due(p["date"])


COUNT_Q = """
query Scheduled($org: OrganizationId!, $ch: ChannelId!) {
  posts(first: 100, input: {organizationId: $org, filter: {status: [scheduled], channelIds: [$ch]}}) {
    edges { node { id } }
  }
}"""


def scheduled_count(published, now):
    """Ask Buffer how many posts are queued; fall back to our own record if the query fails."""
    org, ch = os.environ.get("BUFFER_ORG_ID"), os.environ.get("BUFFER_CHANNEL_ID")
    if org and ch and os.environ.get("BUFFER_API_KEY"):
        res = gql(COUNT_Q, {"org": org, "ch": ch})
        try:
            n = len(res["data"]["posts"]["edges"])
            print(f"Buffer reports {n} scheduled posts")
            return n
        except Exception:
            print("Could not read the Buffer queue, using published.json:", str(res)[:300])
    return sum(1 for v in published.values() if v.get("dueAt", "") > now.isoformat())


def main():
    dry = "--dry-run" in sys.argv
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 3
    plan = json.load(open(os.path.join(HERE, "pins", "plan.json")))
    pub_path = os.path.join(HERE, "published.json")
    published = json.load(open(pub_path)) if os.path.exists(pub_path) else {}
    now = dt.datetime.now(dt.timezone.utc)
    last = (now + dt.timedelta(days=days)).isoformat()
    todo = sorted([p for p in plan if key(p) not in published
                   and dt.datetime.fromisoformat(due_of(p).replace("Z", "+00:00")) > now + dt.timedelta(minutes=30)
                   and due_of(p) <= last], key=due_of)
    left = [p for p in plan if key(p) not in published and due_of(p) > now.isoformat()]
    room = int(os.environ.get("MAX_SCHEDULED", "10")) - (0 if dry else scheduled_count(published, now))
    if len(todo) > max(room, 0):
        print(f"Buffer queue has room for {max(room, 0)}; the rest wait for the next run")
        todo = todo[:max(room, 0)]
    print(f"{len(todo)} pins to schedule now, {len(left)} unscheduled pins left in stock")
    base = os.environ.get("IMAGE_BASE_URL", "").rstrip("/")
    failed = False
    for p in todo:
        inp = {
            "text": p["description"],
            "channelId": os.environ.get("BUFFER_CHANNEL_ID", "DRY"),
            "schedulingType": "automatic",
            "mode": "customScheduled",
            "dueAt": due_of(p),
            "assets": [{"image": {"url": f"{base}/{p['image']}", "metadata": {"altText": p["title"]}}}],
            "metadata": {"pinterest": {"boardServiceId": os.environ.get("PINTEREST_BOARD_ID", "DRY"),
                                       "title": p["title"], "url": p["link"]}},
        }
        if dry:
            print("DRY", key(p), p["kind"], inp["dueAt"], board_for(p) or "default", p["title"][:40]); continue
        board = board_for(p)
        if board:
            inp["metadata"]["pinterest"]["boardServiceId"] = board
        res = gql(MUTATION, {"input": inp})
        out = (res.get("data") or {}).get("createPost") or {}
        if board and "post" not in out and "limit" not in str(out.get("message") or res.get("errors")).lower():
            print(key(p), "keyword board rejected, using the default board:", str(out.get("message") or res.get("errors"))[:200])
            inp["metadata"]["pinterest"]["boardServiceId"] = os.environ.get("PINTEREST_BOARD_ID", "DRY")
            res = gql(MUTATION, {"input": inp})
            out = (res.get("data") or {}).get("createPost") or {}
        if "post" in out:
            published[key(p)] = {"post_id": out["post"]["id"], "dueAt": out["post"]["dueAt"], "kind": p["kind"]}
            print(key(p), p["kind"], "OK", out["post"]["id"])
        else:
            msg = str(out.get("message") or res.get("errors"))
            print(key(p), p["kind"], "FAIL", msg)
            if "limit" in msg.lower():
                print("Buffer queue limit reached; stopping until the next run")
                break
            failed = True
    if not dry:
        json.dump(published, open(pub_path, "w"), indent=2, sort_keys=True)
    if len(left) - len(todo) < 42:
        print("::warning::Fewer than 2 weeks of pins left in stock (3 a day). Ask Claude to generate more.")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
