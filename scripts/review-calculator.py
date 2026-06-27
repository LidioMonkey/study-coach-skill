#!/usr/bin/env python3
"""
review-calculator.py — 计算今日复习清单

供 Hermes Skill 的「每日复习提醒」cron 任务调用。

用法：
  python3 review-calculator.py                    # 今天该复习什么
  python3 review-calculator.py --date 2026-07-01  # 指定日期
  python3 review-calculator.py --json             # 输出 JSON（程序化调用）
  python3 review-calculator.py --markdown         # 输出 Markdown（写入 Obsidian）

输出：今日复习清单
"""

import os
import re
import json
import sys
from datetime import datetime, timedelta

VAULT_PATH = "/root/obsidian-vault"
PROGRESS_DIR = os.path.join(VAULT_PATH, "00-总览", "进度")

# Spaced Repetition 间隔（天）
INTERVALS = [1, 3, 7, 15, 30]
WEAK_MULTIPLIER = 0.5   # 薄弱点间隔减半


def get_target_date(args):
    """从命令行参数获取目标日期"""
    if "--date" in args:
        idx = args.index("--date")
        if idx + 1 < len(args):
            return datetime.strptime(args[idx + 1], "%Y-%m-%d").date()
    return datetime.now().date()


def scan_completed_units():
    """
    扫描所有进度文件，返回所有已完成单元及其完成日期
    """
    completed = []

    if not os.path.isdir(PROGRESS_DIR):
        return completed

    for fname in sorted(os.listdir(PROGRESS_DIR)):
        if not fname.endswith(".md"):
            continue

        filepath = os.path.join(PROGRESS_DIR, fname)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            continue

        # 书名
        book_name = ""
        for line in content.split("\n"):
            if line.startswith("# "):
                book_name = line[2:].strip()
                break

        # 找所有 [x] 行
        for line in content.split("\n"):
            if not (line.startswith("- [x]") or line.startswith("- [X]")):
                continue

            m = re.match(r"- \[[xX]\]\s+(\S+)\s+(.*)", line)
            if not m:
                continue

            unit_id = m.group(1).strip()
            rest = m.group(2)

            title = re.sub(r"✅\d{4}-\d{2}-\d{2}", "", rest)
            title = re.sub(r"⚠️薄弱.*", "", title).strip()
            if not title:
                title = unit_id

            # 完成日期
            date_m = re.search(r"✅(\d{4}-\d{2}-\d{2})", line)
            date_str = date_m.group(1) if date_m else None

            # 薄弱
            is_weak = "⚠️" in line

            if date_str:
                completed.append({
                    "unit_id": unit_id,
                    "title": title,
                    "book_name": book_name,
                    "completed_date": date_str,
                    "weak": is_weak,
                })

    return completed


def calc_review_list(target_date):
    """
    计算 target_date 当天的复习清单
    返回按优先级排序的列表
    """
    units = scan_completed_units()
    reviews = []

    for unit in units:
        try:
            completed = datetime.strptime(unit["completed_date"], "%Y-%m-%d").date()
        except (ValueError, TypeError):
            continue

        if unit["weak"]:
            intervals = [max(0.5, round(i * WEAK_MULTIPLIER)) for i in INTERVALS]
        else:
            intervals = list(INTERVALS)

        for i, interval in enumerate(intervals):
            review_date = completed + timedelta(days=int(interval))

            if review_date == target_date:
                reviews.append({
                    "unit_id": unit["unit_id"],
                    "display_title": f"{unit['book_name']} · {unit['title']}",
                    "review_num": i + 1,
                    "total_reviews": len(intervals),
                    "completed_date": unit["completed_date"],
                    "days_since_learn": (target_date - completed).days,
                    "is_weak": unit["weak"],
                    "priority": 10 * (i + 1) + (5 if unit["weak"] else 0),  # 越早的复习越优先，薄弱点加成
                })
                break  # 一个单元一天只出现一次

    # 排序：优先级高的在前（第1次复习 > 第2次 > ...；薄弱点同级别优先）
    reviews.sort(key=lambda x: (-x["priority"], x["display_title"]))

    return reviews


def format_text(reviews, target_date):
    """格式化为微信推送文本"""
    if not reviews:
        return (
            f"📖 今日复习清单（{target_date}）\n\n"
            f"✅ 今日无复习任务！好好学新内容吧 🫛\n\n"
            f"💡 提示：完成章节后回复「/study 完成 [ID]」标记"
        )

    lines = [
        f"📖 今日复习清单（{target_date}）",
        "",
    ]

    for r in reviews:
        weak_mark = " ⚠️薄弱" if r["is_weak"] else ""
        lines.append(
            f"  {r['review_num']}/{r['total_reviews']}次 "
            f"🔄 {r['display_title']}"
            f"（学于{r['completed_date']}{weak_mark}）"
        )

    total_estimated_min = len(reviews) * 30  # 每项预估30分钟
    lines.extend([
        "",
        f"共 {len(reviews)} 项，预计 {total_estimated_min}~{int(total_estimated_min*1.5)}min",
        "",
        "💡 复习完回复「/study 完成 复习 [ID]」",
    ])

    return "\n".join(lines)


def format_json(reviews, target_date):
    """格式化为 JSON"""
    return json.dumps({
        "date": str(target_date),
        "count": len(reviews),
        "reviews": reviews,
    }, ensure_ascii=False, indent=2)


def format_markdown(reviews, target_date):
    """格式化为 Obsidian Markdown（用于写入 vault）"""
    date_str = str(target_date)
    lines = [
        "---",
        f"date: {date_str}",
        "type: daily-review",
        "---",
        "",
        f"# 今日复习清单（{date_str}）",
        "",
    ]

    for r in reviews:
        weak_mark = " ⚠️" if r["is_weak"] else ""
        check = "- [ ]"  # 未完成
        lines.append(
            f"{check} **{r['display_title']}** "
            f"(第{r['review_num']}/{r['total_reviews']}次复习 | 学于{r['completed_date']}){weak_mark}"
        )

    lines.extend([
        "",
        "---",
        f"> 共 {len(reviews)} 项",
    ])

    return "\n".join(lines)


def main():
    args = sys.argv[1:]
    target_date = get_target_date(args)
    reviews = calc_review_list(target_date)

    output_mode = "text"  # default
    if "--json" in args:
        output_mode = "json"
    elif "--markdown" in args:
        output_mode = "markdown"

    if output_mode == "json":
        print(format_json(reviews, target_date))
    elif output_mode == "markdown":
        print(format_markdown(reviews, target_date))
    else:
        print(format_text(reviews, target_date))


if __name__ == "__main__":
    main()
