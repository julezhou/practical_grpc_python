from pathlib import Path

"""
配置项	作用
OUTPUT_FILE	修改生成的 MD 文件名称
SHOW_HIDDEN	是否扫描隐藏文件
IGNORE_DIRS	指定忽略的文件夹
IGNORE_FILES	指定忽略的文件
"""
# ==================== 配置区域 ====================

# 生成的 Markdown 文件名称
OUTPUT_FILE = "../docs/项目目录结构.md"

# 是否显示隐藏文件和文件夹
SHOW_HIDDEN = True

# 忽略的文件夹名称
IGNORE_DIRS = {
    ".git",
    ".idea",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    "node_modules",
}

# 忽略的文件名称
IGNORE_FILES = {
    ".DS_Store",
}


# ==================================================


def should_ignore(path: Path, is_dir: bool) -> bool:
    """判断是否忽略当前路径"""

    if is_dir:
        return path.name in IGNORE_DIRS

    return path.name in IGNORE_FILES


def scan_directory(directory: Path, prefix: str = "") -> list:
    """
    递归扫描目录，生成树形结构

    directory: 当前扫描目录
    prefix: 树形结构前缀
    """

    result = []

    try:
        items = sorted(
            directory.iterdir(),
            key=lambda p: (not p.is_dir(), p.name.lower())
        )
    except PermissionError:
        return [f"{prefix}└── ⚠️ 无权限访问"]

    # 过滤文件和目录
    filtered_items = []

    for item in items:

        if not SHOW_HIDDEN and item.name.startswith("."):
            continue

        if item.is_dir():
            if should_ignore(item, True):
                continue
        else:
            if should_ignore(item, False):
                continue

            # 排除生成的 Markdown 文件
            if item.name == OUTPUT_FILE:
                continue

        filtered_items.append(item)

    for index, item in enumerate(filtered_items):

        is_last = index == len(filtered_items) - 1

        current_prefix = "└── " if is_last else "├── "
        next_prefix = "    " if is_last else "│   "

        if item.is_dir():
            result.append(
                f"{prefix}{current_prefix}📁 **{item.name}/**"
            )

            result.extend(
                scan_directory(
                    item,
                    prefix + next_prefix
                )
            )

        else:
            result.append(
                f"{prefix}{current_prefix}📄 {item.name}"
            )

    return result


def generate_markdown(root: Path):
    """生成 Markdown 文件"""

    output_path = Path(__file__).resolve().parent / OUTPUT_FILE

    # 删除旧文件
    if output_path.exists():
        output_path.unlink()

    # 扫描目录
    structure = scan_directory(root)

    # 生成 Markdown 内容
    lines = [
        f"# {root.name} 项目目录结构",
        "",
        f"> 根目录：`{root}`",
        "",
        "## 目录树",
        "",
        "```text",
        f"📁 {root.name}/",
        *structure,
        "```",
        "",
        "## 图标说明",
        "",
        "- 📁 文件夹",
        "- 📄 文件",
        "- ⚠️ 无权限访问",
        "",
    ]

    # 写入 Markdown
    output_path.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )

    print(f"目录扫描完成！")
    print(f"扫描目录：{root}")
    print(f"生成文件：{output_path}")


def main():
    # 以脚本所在目录作为扫描根目录
    root = Path(__file__).resolve().parent.parent

    generate_markdown(root)


if __name__ == "__main__":
    main()
