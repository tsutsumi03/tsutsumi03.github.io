"""App Store の公開情報から、各アプリの最新版の公開日とバージョンを取り、_data/store.json に書く。

_data/apps.yml の store の URL をキーにするので、アプリを足したときにここを直す必要はない。
通信に失敗したら、何も書かずに異常終了する (ワークフローが止まり、公開中のページがそのまま残る)。
"""
import json
import re
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "_data"
JST = timezone(timedelta(hours=9))
STORE = re.compile(r"^\s+store:\s*(https://apps\.apple\.com/([a-z]{2})/\S*?id(\d+)\S*)", re.M)


def lookup(country, ids):
    url = f"https://itunes.apple.com/lookup?country={country}&id={','.join(ids)}"
    for attempt in range(4):
        if attempt:
            time.sleep(10 * attempt)
        try:
            with urllib.request.urlopen(url, timeout=30) as res:
                results = json.load(res)["results"]
            if results:
                return {str(r["trackId"]): r for r in results}
            error = "結果が 0 件"
        except (OSError, ValueError, KeyError) as e:
            error = e
        print(f"取得に失敗 ({country}): {error}", file=sys.stderr)
    sys.exit("App Store の情報を取得できなかったため、中止します")


def main():
    by_country = defaultdict(dict)
    for url, country, app_id in STORE.findall((DATA / "apps.yml").read_text(encoding="utf-8")):
        by_country[country][app_id] = url
    if not by_country:
        sys.exit("_data/apps.yml に App Store の URL が見つかりません")

    store = {}
    for country, urls in by_country.items():
        found = lookup(country, list(urls))
        for app_id, url in urls.items():
            if app_id not in found:
                # 公開直後や配信停止のアプリ。ほかのアプリの更新は止めない
                print(f"::warning::App Store に見つからないため、最終更新を表示しません: {url}")
                continue
            app = found[app_id]
            released = datetime.fromisoformat(app["currentVersionReleaseDate"].replace("Z", "+00:00"))
            store[url] = {"updated": released.astimezone(JST).strftime("%Y-%m-%d"), "version": app["version"]}
            print(store[url]["updated"], app["version"], app["trackName"])

    (DATA / "store.json").write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


main()
