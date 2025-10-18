import requests
from bs4 import BeautifulSoup
import re

text = '座位预选.txt'

url = "https://www.csair.com/cn/tourguide/faq/reserve/seat-select.shtml"
headers = {"User-Agent": "Mozilla/5.0"}
resp = requests.get(url, headers=headers)
resp.encoding = "utf-8"
soup = BeautifulSoup(resp.text, "html.parser")

items = []
for q in soup.find_all("div", class_="dc_q"):
    title = q.find("div", class_="dc_qt").get_text(strip=True)
    title = re.sub(r"^\d+\.\s*", "", title)
    content = q.find("div", class_="dc_qa").get_text("\n", strip=True)
    items.append({"title": title, "content": content})

with open(text, "w", encoding="utf-8") as f:
    for i, it in enumerate(items, 1):
        f.write(f"Q{i}: {it['title']}\n")
        f.write("A:\n")
        content = re.sub(r"\n+", "\n\n", it["content"].strip())
        f.write(content + "\n\n\n")

print(f"已写入文件：{text}")
