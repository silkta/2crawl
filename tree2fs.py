#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import sys
from pathlib import Path

MARKERS = ("├──", "└──")

def parse_tree_lines(lines):
    """
    Parse 'tree' style text into a list of (path_parts, is_dir)
    Rules:
      - depth is inferred from the position of the marker (├──/└──)
      - ending with '/' => directory; otherwise => file
      - the very first non-empty line is treated as root label (ignored except its name if endswith '/')
    """
    items = []
    root_name = None
    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue

        # first non-empty line -> root; drop trailing slash for label
        if root_name is None:
            root_name = line.strip().rstrip("/")
            continue

        # find marker position
        pos = None
        marker = None
        for m in MARKERS:
            idx = line.find(m)
            if idx != -1:
                pos = idx
                marker = m
                break
        if pos is None:
            # lines like "│   " (pure padding) or comments: skip
            continue

        # depth heuristic: groups of 4 chars (common from `tree -I`) before marker
        # count spaces or drawing chars until marker start
        prefix = line[:pos]
        # normalize tabs just in case
        prefix = prefix.replace("\t", "    ")
        depth = len(prefix) // 4

        name = line[pos + len(marker):].strip()
        is_dir = name.endswith("/")
        clean = name.rstrip("/")

        # build parts by depth (root at depth -1 relative to items)
        path_parts = ["<ROOT>"] + [None] * depth + [clean]
        items.append((depth, clean, is_dir))
    # now convert to real paths by maintaining a stack
    stack = []
    paths = []
    for depth, name, is_dir in items:
        # shrink or extend stack to current depth
        while len(stack) > depth:
            stack.pop()
        # ensure stack has 'depth' elements (parents)
        while len(stack) < depth:
            stack.append(stack[-1] if stack else "")
        stack = stack[:depth]
        parent = "/".join(p for p in stack if p)
        full = f"{parent}/{name}" if parent else name
        paths.append((full, is_dir))
        # push directory names to stack scope for children
        if is_dir:
            stack.append(full)
    return paths, root_name or ""

def realize(paths, root, apply=False, shell=False):
    cmds = []
    for p, is_dir in paths:
        target = (root / p).resolve()
        if is_dir:
            if shell:
                cmds.append(f'mkdir -p "{target}"')
            elif apply:
                target.mkdir(parents=True, exist_ok=True)
        else:
            if shell:
                cmds.append(f'mkdir -p "{target.parent}" && touch "{target}"')
            elif apply:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.touch(exist_ok=True)
    return cmds

def main():
    ap = argparse.ArgumentParser(
        description="Convert an ASCII tree diagram into folders/files or shell commands."
    )
    ap.add_argument("-i", "--input", type=Path, help="Path to the tree text file. Omit to read from stdin.")
    ap.add_argument("-r", "--root", type=Path, default=Path("."), help="Output root directory (default: current dir).")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true", help="Actually create folders/files.")
    g.add_argument("--shell", action="store_true", help="Print bash commands instead of creating anything.")
    ap.add_argument("--dry-run", action="store_true", help="Preview parsed results only.")
    args = ap.parse_args()

    text = (args.input.read_text(encoding="utf-8") if args.input else sys.stdin.read())
    lines = text.splitlines()
    paths, root_label = parse_tree_lines(lines)

    if args.dry_run:
        print("# Preview (is_dir  path)")
        for p, is_dir in paths:
            print(f"{'DIR ' if is_dir else 'FILE'}  {args.root / p}")
        return

    if args.shell:
        cmds = realize(paths, args.root, apply=False, shell=True)
        print("\n".join(cmds))
        return

    if args.apply:
        realize(paths, args.root, apply=True, shell=False)
        print(f"Done. Created under: {args.root.resolve()}")
    else:
        # default: print shell as a safe preview
        cmds = realize(paths, args.root, apply=False, shell=True)
        print("# Defaulting to shell preview. Add --apply to execute.")
        print("\n".join(cmds))

if __name__ == "__main__":
    main()
