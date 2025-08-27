#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import json
import requests
import sys
import csv
from datetime import datetime

def main():
    """
    JグランツAPIから指定されたキーワードで補助金情報を検索し、
    募集中のものから指定された項目を抽出してJSONファイルに出力するスクリプト
    """
    # ① 検索キーワードを定義
    KEYWORDS = ["DX", "医療", "介護", "ケア", "働き方", "働く", "リスキリング", "病院", "医療機関", "診療", "看護", "AI", "高齢者"]
    print(f"▶ 検索キーワード: {', '.join(KEYWORDS)}")

    # 出力ファイル名を「補助金情報.csv」に固定
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_file = os.path.join(script_dir, "補助金情報.csv")
    print(f"▶ 出力ファイル: {output_file}")

    all_subsidies = {} # 補助金IDをキーにして重複を除外するための辞書

    # 2. 各キーワードでJグランツAPIを呼び出し、結果を統合
    api_url = "https://api.jgrants-portal.go.jp/exp/v1/public/subsidies"
    for keyword in KEYWORDS:
        print(f"▶ 「{keyword}」で検索中...")
        try:
            params = {
                "keyword": keyword,
                "sort": "created_date",
                "order": "DESC",
                "acceptance": "1"  # ③ 募集期間中のものだけを対象
            }
            response = requests.get(api_url, params=params)
            response.raise_for_status()  # HTTPエラーがあれば例外を発生させる
            api_data = response.json()

            if "result" in api_data and api_data["result"]:
                for item in api_data["result"]:
                    # IDをキーにして辞書に格納し、重複を自動的に排除
                    all_subsidies[item["id"]] = item
                print(f"  - {len(api_data['result'])}件見つかりました。")
            else:
                print("  - 対象の補助金情報は見つかりませんでした。")

        except requests.exceptions.RequestException as e:
            print(f"エラー: 「{keyword}」の検索中にAPIリクエストが失敗しました: {e}", file=sys.stderr)
            # 一つのキーワードで失敗しても処理を続ける
            continue

    if not all_subsidies:
        print("▶ すべてのキーワードで対象の補助金情報が見つかりませんでした。")
        sys.exit(0)

    print(f"\n▶ 合計{len(all_subsidies)}件のユニークな補助金情報を取得しました。")

    # 3. ② 指定された項目を抽出し、さらに詳細情報を取得
    print("▶ 各補助金の詳細情報を取得中...")
    parsed_data = []
    detail_api_base_url = "https://api.jgrants-portal.go.jp/exp/v1/public/subsidies/id/"
    total_count = len(all_subsidies)

    # 新しい順（IDの降順）にソートして結果を安定させる
    sorted_subsidies = sorted(all_subsidies.values(), key=lambda x: x['id'], reverse=True)

    for i, item in enumerate(sorted_subsidies):
        title = item.get("title", "名称不明")
        print(f"  - ({i+1}/{total_count}) 「{title}」")

        # 募集期間のフォーマット
        start_dt_str = item.get("acceptance_start_datetime")
        end_dt_str = item.get("acceptance_end_datetime")
        start_date = datetime.fromisoformat(start_dt_str.replace('Z', '+00:00')).strftime('%Y-%m-%d') if start_dt_str else "開始日不明"
        end_date = datetime.fromisoformat(end_dt_str.replace('Z', '+00:00')).strftime('%Y-%m-%d') if end_dt_str else "終了日不明"

        # 詳細APIから「サマリー」と「URL」を取得
        # 詳細APIから「補助金上限額」「補助率」「URL」を取得
        # リスト取得時の値をデフォルトとして使用
        subsidy_max_limit = item.get("subsidy_max_limit", "情報なし")
        subsidy_rate = "情報なし"
        detail_url = "取得失敗"
        try:
            detail_response = requests.get(f"{detail_api_base_url}{item['id']}")
            detail_response.raise_for_status()
            detail_api_data = detail_response.json()

            if "result" in detail_api_data and detail_api_data["result"]:
                detail_item = detail_api_data["result"][0]
                # 詳細情報があれば、その値で上書きする
                subsidy_max_limit = detail_item.get("subsidy_max_limit", subsidy_max_limit)
                subsidy_rate = detail_item.get("subsidy_rate", "情報なし")
                detail_url = detail_item.get("front_subsidy_detail_page_url", "URLなし")
            else:
                detail_url = "URLなし"

        except requests.exceptions.RequestException as e:
            print(f"    - エラー: 詳細情報の取得に失敗しました: {e}", file=sys.stderr)
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            print(f"    - エラー: 詳細情報の解析に失敗しました: {e}", file=sys.stderr)

        parsed_data.append({
            "補助金名": title,
            "補助金上限額": subsidy_max_limit,
            "補助率": subsidy_rate,
            "対象地域": item.get("target_area_search", "情報なし"),
            "従業員数の上限": item.get("target_number_of_employees", "情報なし"),
            "募集期間": f"{start_date} ～ {end_date}",
            "詳細URL": detail_url
        })

    # 4. 結果をCSVファイルに保存
    try:
        with open(output_file, 'w', encoding='utf-8-sig', newline='') as f:
            if not parsed_data:
                print("▶ 書き込むデータがありません。")
                return
            fieldnames = parsed_data[0].keys()
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(parsed_data)
        print(f"▶ 処理が完了しました。結果を {output_file} に保存しました。")
    except Exception as e:
        print(f"エラー: ファイルの書き込みに失敗しました: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
