#!/usr/bin/env python3
import sys
import re


def convert_md_to_rst(md_path, rst_path):
    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    rst_lines = []
    in_code_block = False
    code_block_indent = "   "
    code_block_lang = ""

    for line in lines:
        line_stripped = line.strip()

        # Handle code blocks
        if line_stripped.startswith("```"):
            if in_code_block:
                in_code_block = False
                rst_lines.append("\n")
            else:
                in_code_block = True
                code_block_lang = line_stripped[3:].strip()
                if not code_block_lang:
                    code_block_lang = "text"
                rst_lines.append(f".. code:: {code_block_lang}\n\n")
            continue

        if in_code_block:
            # Code block lines must be indented
            if line_stripped == "":
                rst_lines.append("\n")
            else:
                rst_lines.append(code_block_indent + line)
            continue

        # Convert headers
        if line.startswith("# "):
            title = line[2:].strip()
            border = "=" * len(title)
            rst_lines.append(f"{border}\n{title}\n{border}\n")
            continue
        elif line.startswith("## "):
            title = line[3:].strip()
            border = "=" * len(title)
            rst_lines.append(f"\n{title}\n{border}\n")
            continue
        elif line.startswith("### "):
            title = line[4:].strip()
            border = "-" * len(title)
            rst_lines.append(f"\n{title}\n{border}\n")
            continue
        elif line.startswith("#### "):
            title = line[5:].strip()
            border = "~" * len(title)
            rst_lines.append(f"\n{title}\n{border}\n")
            continue

        # Convert metadata fields
        metadata_match = re.match(
            r"^\*\*(Version|Date|Manual section|Manual group):\*\*\s*(.*)$",
            line_stripped,
        )
        if metadata_match:
            field, val = metadata_match.groups()
            rst_lines.append(f":{field}: {val}\n")
            continue

        # Convert inline styles
        # Double backticks for inline code
        # Markdown `code` -> RST ``code``
        # We need to make sure we don't double up existing double
        # backticks or mess up triple ones.
        processed_line = line
        processed_line = re.sub(r"(?<!`)(`)([^`\n]+)\1(?!`)", r"$$\2$$", processed_line)
        processed_line = processed_line.replace("$$", "``")

        # Convert bold **text** to RST **text** (same)
        # Convert **bold**(num) to RST **bold**\ (num) for man links
        processed_line = re.sub(r"\*\*([^*]+)\*\*\(", r"**\1**\\ (", processed_line)

        # Convert link <url> to url
        processed_line = re.sub(r"<(https?://[^>]+)>", r"\1", processed_line)

        # Convert line breaks <br /> to spaces/newline
        processed_line = processed_line.replace("<br />", "  ")

        rst_lines.append(processed_line)

    # Post-process list items indentation and blank lines
    final_rst = "".join(rst_lines)

    # Write out the rst file
    with open(rst_path, "w", encoding="utf-8") as f:
        f.write(final_rst)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: md2rst.py input.md output.rst")
        sys.exit(1)
    convert_md_to_rst(sys.argv[1], sys.argv[2])
