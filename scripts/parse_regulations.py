"""把公开法规 HTML 解析成逐条 JSONL，供 P1 法规检索使用。

只处理 data/raw/regulations/ 下的公开文本快照；输出：
  data/processed/regulations.jsonl
  data/processed/regulations_meta.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "regulations"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

DOCS = [
    {
        "file": "01_中国共产党纪律处分条例_2023.html",
        "doc_id": "jilv_chufen_tiaoli",
        "title": "中国共产党纪律处分条例",
        "short_title": "纪律处分条例",
        "source_url": "https://www.gov.cn/zhengce/202312/content_6922758.htm",
        "note": "2023年12月修订",
    },
    {
        "file": "02_中华人民共和国监察法.html",
        "doc_id": "jiancha_fa",
        "title": "中华人民共和国监察法",
        "short_title": "监察法",
        "source_url": "http://www.npc.gov.cn/c2/c30834/202502/t20250205_442676.html",
        "note": "中国人大网公开文本",
    },
    {
        "file": "03_中华人民共和国监察法实施条例.html",
        "doc_id": "jiancha_fa_shishi_tiaoli",
        "title": "中华人民共和国监察法实施条例",
        "short_title": "监察法实施条例",
        "source_url": "https://xianyang.qinfeng.gov.cn/info/1072/69012.htm",
        "note": "国家监察委员会公告第2号转载页",
    },
    {
        "file": "04_中国共产党纪律检查机关监督执纪工作规则.html",
        "doc_id": "jiandu_zhiji_gongzuo_guize",
        "title": "中国共产党纪律检查机关监督执纪工作规则",
        "short_title": "监督执纪工作规则",
        "source_url": "https://www.nmgjjjc.gov.cn/single/2023/05/12/23051215110429732732-18050211181392910050.html",
        "note": "官方媒体转载页",
    },
    {
        "file": "05_纪检监察机关处理检举控告工作规则.html",
        "doc_id": "jianju_konggao_gongzuo_guize",
        "title": "纪检监察机关处理检举控告工作规则",
        "short_title": "处理检举控告工作规则",
        "source_url": "http://zhejiang.12388.gov.cn/pzjg/szjgjgw/m/law-d10.html",
        "note": "12388 举报网站公开文本",
    },
    {
        "file": "06_中华人民共和国公职人员政务处分法.html",
        "doc_id": "zhengwu_chufen_fa",
        "title": "中华人民共和国公职人员政务处分法",
        "short_title": "政务处分法",
        "source_url": "https://www.spp.gov.cn/spp/fl/202006/t20200620_466985.shtml",
        "note": "最高人民检察院门户网公开文本",
    },
    {
        "file": "07_中国共产党纪律检查委员会工作条例.html",
        "doc_id": "jiwei_gongzuo_tiaoli",
        "title": "中国共产党纪律检查委员会工作条例",
        "short_title": "纪委工作条例",
        "source_url": "https://www.gov.cn/zhengce/2022-01/04/content_5666380.htm",
        "note": "2021年12月发布",
    },
]

ARTICLE_RE = re.compile(r"(?m)^\s*(第[零〇一二两三四五六七八九十百千]+条(?:之[一二三四五六七八九十]+)?)\s*")
ANY_ARTICLE_RE = re.compile(r"第[零〇一二两三四五六七八九十百千]+条(?:之[一二三四五六七八九十]+)?")

# 注意：一些政府站点把正文整体包在 <form> 里，不能删除 form；
# 只去除脚本/样式，正文容器再由“包含第一、二条的最小容器”启发式确定。
BAD_TAGS = ["script", "style", "noscript"]


def pick_main_text(soup: BeautifulSoup) -> str:
    for tag in soup(BAD_TAGS):
        tag.decompose()

    candidates = []
    for tag in soup.find_all(["div", "article", "section", "td", "main"]):
        text = tag.get_text("\n", strip=True)
        if "第一条" not in text or "第二条" not in text:
            continue
        n_articles = len(ANY_ARTICLE_RE.findall(text))
        if n_articles < 5:
            continue
        # 优先取覆盖全文但不是全页导航的最小容器
        candidates.append((len(text), n_articles, text))

    if candidates:
        candidates.sort(key=lambda x: x[0])
        return candidates[0][2]

    # fallback：整页文本
    return soup.get_text("\n", strip=True)


def split_articles(text: str) -> list[tuple[str, str]]:
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    matches = list(ARTICLE_RE.finditer(text))
    if not matches:
        # 某些页面没有把“条”放在行首，退回到全页匹配
        matches = list(re.finditer(r"(第[零〇一二两三四五六七八九十百千]+条(?:之[一二三四五六七八九十]+)?)", text))
    articles = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end].strip(" \n\r\t;；。")
        if not body:
            continue
        articles.append((m.group(1), body))
    return articles


def main() -> None:
    records = []
    meta = []
    for doc in DOCS:
        path = RAW / doc["file"]
        html = path.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")
        main_text = pick_main_text(soup)
        articles = split_articles(main_text)
        for idx, (article_no, body) in enumerate(articles, start=1):
            records.append(
                {
                    "doc_id": doc["doc_id"],
                    "title": doc["title"],
                    "short_title": doc["short_title"],
                    "source_url": doc["source_url"],
                    "article_no": article_no,
                    "article_index": idx,
                    "text": body,
                }
            )
        meta.append(
            {
                "doc_id": doc["doc_id"],
                "title": doc["title"],
                "short_title": doc["short_title"],
                "source_url": doc["source_url"],
                "note": doc["note"],
                "file": doc["file"],
                "n_articles": len(articles),
                "chars": len(main_text),
            }
        )
        print(f"{doc['short_title']}: {len(articles)} articles, {len(main_text)} chars")

    with (OUT / "regulations.jsonl").open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (OUT / "regulations_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "regulations_fulltext.txt").write_text("\n\n".join(
        f"【{r['short_title']}】{r['article_no']}\n{r['text']}" for r in records
    ), encoding="utf-8")
    print(f"total: {len(records)} articles -> {OUT / 'regulations.jsonl'}")


if __name__ == "__main__":
    main()
