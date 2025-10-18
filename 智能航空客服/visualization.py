from main import app

# 生成 PNG 数据
png_bytes = app.get_graph(xray=True).draw_mermaid_png()

# 保存到文件
with open("workflow.png", "wb") as f:
    f.write(png_bytes)

print("workflow.png 已保存")
