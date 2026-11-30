#!/usr/bin/env python3
"""Weekly performance collector. Pulls per-post metrics for sent pins from the Buffer API
and appends them to reports/metrics.csv, then writes reports/weekly_<date>.md.

Only numbers the platform returns are recorded. Sales come from reports/sales.csv,
which is filled from the MPC seller account (MPC has no public API).
Env: BUFFER_API_KEY, BUFFER_ORG_ID, BUFFER_CHANNEL_ID
"""
import csv, json, os, datetime as dt
from publish import gql

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "reports")
Q = """
query Sent($input: PostsInput!, $first: Int, $after: String) {
  posts(input: $input, first: $first, after: $after) {
    edges { node { id text dueAt sentAt status metrics { type value } } }
    pageInfo { hasNextPage endCursor }
  }
}"""


def main():
    os.makedirs(R, exist_ok=True)
    today = dt.date.today()
    inp = {"organizationId": os.environ["BUFFER_ORG_ID"],
           "filter": {"channelIds": [os.environ["BUFFER_CHANNEL_ID"]], "status": ["sent"]}}
    rows, after = [], None
    while True:
        res = gql(Q, {"input": inp, "first": 50, "after": after})
        if res.get("errors"):
            raise SystemExit(f"Buffer API error: {res['errors']}")
        data = res["data"]["posts"]
        for e in data["edges"]:
            n = e["node"]; m = {x["type"]: x["value"] for x in (n.get("metrics") or [])}
            rows.append({"collected": today.isoformat(), "post_id": n["id"], "sent_at": n.get("sentAt"),
                         "impressions": m.get("impressions"), "saves": m.get("saves"),
                         "reactions": m.get("reactions"), "comments": m.get("comments"),
                         "text": (n.get("text") or "")[:80]})
        if not data["pageInfo"]["hasNextPage"]:
            break
        after = data["pageInfo"]["endCursor"]
    path = os.path.join(R, "metrics.csv"); new = not os.path.exists(path)
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["collected"])
        if new: w.writeheader()
        w.writerows(rows)
    sales_path = os.path.join(R, "sales.csv")
    sales = list(csv.DictReader(open(sales_path))) if os.path.exists(sales_path) else []
    units = sum(int(s.get("units") or 0) for s in sales)
    imp = sum(int(r["impressions"] or 0) for r in rows); saves = sum(int(r["saves"] or 0) for r in rows)
    top = sorted(rows, key=lambda r: int(r["saves"] or 0), reverse=True)[:3]
    md = [f"# UNSAID weekly report {today}", "",
          f"- Pins sent (all time): {len(rows)}",
          f"- Impressions (latest, all pins): {imp}",
          f"- Saves (latest, all pins): {saves}",
          f"- Decks sold (from sales.csv): {units}",
          f"- Net profit estimate: {units} x 15,000 KRW = {units*15000:,} KRW (target 300,000 KRW/month)",
          "", "## Top pins by saves"] + [f"- {r['saves']} saves, {r['impressions']} impressions: {r['text']}" for r in top]
    open(os.path.join(R, f"weekly_{today}.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
