import argparse
import csv
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request


API_BASE = "https://www.steamdt.com/api"


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def steamdt_timestamp():
    base = str(int(time.time() * 1000))[:12]
    checksum = sum(int(ch) for ch in base) % 10
    return base + str(checksum)


def request_json(url, method="GET", payload=None):
    data = None
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.steamdt.com/mkt",
        "x-device-id": "",
        "x-device": "1",
        "x-app-version": "1.0.0",
        "access-token": "",
        "x-currency": "CNY",
        "language": "zh_CN",
    }

    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
        headers["Origin"] = "https://www.steamdt.com"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def autocomplete(keyword):
    ts = steamdt_timestamp()
    query = urllib.parse.urlencode({"content": keyword, "timestamp": ts})
    url = f"{API_BASE}/user/skin/v1/auto-completion?{query}"
    return request_json(url)["data"]


def fetch_market_page(keyword, next_id="", page_size=20, sort="pvNums:desc"):
    data_field, sort_type = sort.split(":", 1)
    ts = steamdt_timestamp()
    url = f"{API_BASE}/skin/market/v3/page?timestamp={ts}"
    payload = {
        "dataField": data_field,
        "dataRange": "",
        "sortType": sort_type,
        "nextId": next_id,
        "queryName": keyword,
        "pageSize": page_size,
        "timestamp": ts,
    }
    result = request_json(url, method="POST", payload=payload)
    if not result.get("success"):
        raise RuntimeError(result)
    return result["data"]


def crawl_market(keyword, page_size=20, delay=0.8, max_pages=None):
    items = []
    next_id = ""
    page = 0

    while True:
        page += 1
        data = fetch_market_page(keyword, next_id=next_id, page_size=page_size)
        page_items = data.get("list") or []
        items.extend(page_items)

        print(
            f"page={page} got={len(page_items)} total_saved={len(items)} "
            f"nextId={data.get('nextId')}"
        )

        next_id = data.get("nextId")
        if not next_id:
            break
        if max_pages and page >= max_pages:
            break
        time.sleep(delay)

    return items


def flatten_prices(item):
    prices = {}
    for price in item.get("sellingPriceList") or []:
        platform = price.get("platform")
        if platform:
            prices[f"{platform}_price"] = price.get("price")
            prices[f"{platform}_updated"] = price.get("lastUpdate")
            prices[f"{platform}_link"] = price.get("link")
    return prices


def save_json(items, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def save_csv(items, path):
    base_fields = [
        "id",
        "name",
        "shortName",
        "marketHashName",
        "marketShortName",
        "imageUrl",
        "qualityName",
        "rarityName",
        "exteriorName",
        "sellNum",
        "increasePrice",
    ]
    platforms = [
        "c5",
        "buff",
        "youpin",
        "steam",
        "dmarket",
        "csmoney",
        "skinport",
        "waxpeer",
        "haloskins",
    ]
    price_fields = []
    for platform in platforms:
        price_fields.extend(
            [f"{platform}_price", f"{platform}_updated", f"{platform}_link"]
        )

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=base_fields + price_fields)
        writer.writeheader()
        for item in items:
            row = {field: item.get(field) for field in base_fields}
            row.update(flatten_prices(item))
            writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description="Crawl SteamDT market items.")
    parser.add_argument("--keyword", default="\u8774\u8776\u5200", help="search keyword")
    parser.add_argument("--json", default="steamdt_items.json", help="output JSON path")
    parser.add_argument("--csv", default="steamdt_items.csv", help="output CSV path")
    parser.add_argument("--page-size", type=int, default=20)
    parser.add_argument("--delay", type=float, default=0.8)
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--suggest", action="store_true", help="print autocomplete results")
    args = parser.parse_args()

    if args.suggest:
        suggestions = autocomplete(args.keyword)
        for item in suggestions[:20]:
            print(f"{item.get('name')} | {item.get('marketHashName')}")
        return

    items = crawl_market(
        keyword=args.keyword,
        page_size=args.page_size,
        delay=args.delay,
        max_pages=args.max_pages,
    )
    save_json(items, args.json)
    save_csv(items, args.csv)
    print(f"saved json: {args.json}")
    print(f"saved csv: {args.csv}")


if __name__ == "__main__":
    main()
