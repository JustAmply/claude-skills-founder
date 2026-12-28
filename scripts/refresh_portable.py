"""Regenerate the portable Founder skills from an upstream Git revision."""

import argparse
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
MIDDLE_DOT = "\N{MIDDLE DOT}"
LEDGER = "references/evidence-ledger.md"
RESOURCE_FILES = ("SKILL.md", "LICENSE.txt", "references/conventions.md", LEDGER)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8")


def git_blobs(revision):
    paths = ("plugin/skills", "plugin/shared", "plugin/LICENSE.txt")
    files = {}
    for entry in git("ls-tree", "-r", "-z", revision, "--", *paths).split("\0"):
        if not entry:
            continue
        attributes, path = entry.split("\t", 1)
        mode, kind, oid = attributes.split(" ")
        if (mode, kind) != ("100644", "blob"):
            raise ValueError(f"{path}: expected a regular, non-executable Git file")
        files[path] = git("cat-file", "blob", oid)
    if any(path not in files for path in ("plugin/shared/conventions.md", "plugin/LICENSE.txt")):
        raise ValueError("Upstream is missing the shared conventions or license")
    return files


def replace_once(text, old, new, source):
    if text.count(old) != 1:
        raise ValueError(f"{source}: expected one occurrence of {old!r}")
    return text.replace(old, new)


def portable_rules(text, has_ledger):
    if has_ledger:
        text = replace_once(
            text,
            "Read `shared/evidence-ledger.md` in this plugin",
            "Read the [evidence ledger rules](evidence-ledger.md)",
            "conventions",
        )
        text = replace_once(
            text,
            "replacing any earlier version",
            "replacing any earlier version except for the append-only `founder/evidence.md`",
            "conventions",
        )
    elif "evidence-ledger.md" in text:
        raise ValueError("Missing upstream evidence ledger")
    text = replace_once(text, "Each skill in this plugin", "Each Founder skill", "conventions")
    text = replace_once(
        text,
        "Save your output to `founder/<skill-name>.md`",
        'Save your output to the `founder/` file listed under "Saves to"',
        "conventions",
    )
    text = replace_once(
        text,
        "The first line of the file is a comment:",
        "Use the output filename without `.md` as `<skill-name>` in the first-line comment:",
        "conventions",
    )
    return text.replace(MIDDLE_DOT, "|")


def portable_skill(text, name, has_ledger):
    if not text.startswith("---\n"):
        raise ValueError(f"{name}: missing frontmatter")
    metadata, separator, body = text[4:].partition("\n---\n")
    fields = {}
    for line in metadata.splitlines():
        key, colon, value = line.partition(": ")
        if not colon or key in fields:
            raise ValueError(f"{name}: expected unique, single-line frontmatter fields")
        fields[key] = value.strip()
    if not separator or fields.keys() != {"name", "description", "argument-hint", "allowed-tools"}:
        raise ValueError(f"{name}: upstream frontmatter format changed")
    if fields["name"] != name or not 1 <= len(fields["description"]) <= 1024:
        raise ValueError(f"{name}: invalid name or description")

    body = replace_once(body, "Input: $ARGUMENTS", "Use the founder's current request as input.", name)
    conventions = "`${CLAUDE_PLUGIN_ROOT}/shared/conventions.md`"
    link = "[shared conventions](references/conventions.md)"
    if has_ledger:
        body = body.replace(
            "`${CLAUDE_PLUGIN_ROOT}/shared/evidence-ledger.md`",
            f"[evidence ledger rules]({LEDGER})",
        )
    if name == "evidence":
        ledger = f"[evidence ledger rules]({LEDGER})"
        body = replace_once(body, f"Read {conventions} and {ledger} and follow both",
                            f"Read the {link} and {ledger} and follow both", name)
    else:
        body = replace_once(body, f"Read {conventions} and follow it",
                            f"Read the {link} relative to this skill file and follow them", name)
    body = re.sub(r"/founder:([a-z0-9-]+)", r"founder-\1", body).replace(MIDDLE_DOT, "|")

    expected_output = f"- Saves to: `founder/{name}.md`"
    if name == "evidence":
        expected_output += ", adding to it and never replacing it"
    if name == "status":
        expected_output = "- Saves to: nothing"
        exception = (
            "The saving steps in section 1 of the conventions do not apply here. Sections 3 and 4 do"
            if "The saving steps in section 1" in body
            else "Rule 4 of the conventions does not apply here. Rules 6 and 7 do"
        )
        body = replace_once(
            body,
            exception + ": never invent a fact, a date or a number that is not in the folder.",
            'Skip the "When you finish" steps in the shared conventions. '
            "Use only facts, dates, and numbers recorded in the folder. "
            "Read the date from the header comment in both older files with a middle dot separator and current files with a pipe.",
            name,
        )
    if expected_output not in body.splitlines() or re.search(r"\$\{CLAUDE_|\$ARGUMENTS|(?m:^!\x60)", body):
        raise ValueError(f"{name}: output path or Claude-specific syntax changed")

    return f"---\nname: founder-{name}\ndescription: {fields['description']}\n---\n{body}"


def render(revision):
    blobs = git_blobs(revision)
    ledger = blobs.pop("plugin/shared/evidence-ledger.md", None)
    if ledger is not None and not ledger.strip():
        raise ValueError("Empty upstream evidence ledger")
    rules = portable_rules(blobs.pop("plugin/shared/conventions.md"), ledger is not None)
    license_text = blobs.pop("plugin/LICENSE.txt")
    if not blobs:
        raise ValueError("No upstream skills found")
    files = {Path("UPSTREAM_COMMIT"): revision + "\n"}
    for source, text in blobs.items():
        parts = source.split("/")
        if len(parts) != 4 or parts[-1] != "SKILL.md":
            raise ValueError(f"{source}: additional upstream resources need explicit support")
        name = parts[2]
        if not NAME.fullmatch(name) or len("founder-" + name) > 64:
            raise ValueError(f"{source}: invalid skill name")
        directory = Path("skills") / ("founder-" + name)
        files.update(
            {
                directory / "SKILL.md": portable_skill(text, name, ledger is not None),
                directory / "references/conventions.md": rules,
                directory / "LICENSE.txt": license_text,
            }
        )
        if ledger is not None:
            files[directory / LEDGER] = ledger.replace(MIDDLE_DOT, "|")
    return files


def guard(path, *, directory=False):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError(f"Unexpected link at {path.relative_to(ROOT)}")
    if path.exists() and not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"Unexpected file type at {path.relative_to(ROOT)}")


def synchronize(files, check):
    skills = ROOT / "skills"
    guard(skills, directory=True)
    existing = set()
    for folder in skills.iterdir() if skills.exists() else ():
        if not folder.name.startswith("founder-") or not NAME.fullmatch(folder.name):
            raise ValueError(f"Unexpected path in generated skills: {folder.name}")
        guard(folder, directory=True)
        guard(folder / "references", directory=True)
        paths = {path for path in folder.iterdir() if path.name != "references"}
        references = folder / "references"
        if references.exists():
            paths.update(references.iterdir())
        for path in paths:
            if path.relative_to(folder).as_posix() not in RESOURCE_FILES:
                raise ValueError(f"Unexpected path in generated skill: {path.relative_to(ROOT)}")
            guard(path)
            existing.add(path.relative_to(ROOT))

    changes = {}
    for path, content in files.items():
        destination = ROOT / path
        guard(destination)
        if not destination.exists() or destination.read_text(encoding="utf-8") != content:
            changes[path] = content
    obsolete = existing - files.keys()
    if check and (changes or obsolete):
        raise ValueError("Portable skills differ from the selected upstream revision")
    if check:
        return
    for path, content in changes.items():
        destination = ROOT / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")
    for path in sorted(obsolete):
        (ROOT / path).unlink()
    generated_folders = {path.parts[1] for path in files if path.parts[0] == "skills"}
    for folder in skills.iterdir():
        if folder.name not in generated_folders:
            references = folder / "references"
            if references.exists():
                references.rmdir()
            folder.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="Fetched upstream Git revision")
    parser.add_argument("--check", action="store_true", help="Verify without writing files")
    args = parser.parse_args()
    try:
        revision = git("rev-parse", "--verify", "--end-of-options", args.revision + "^{commit}").strip()
        files = render(revision)
        synchronize(files, args.check)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Could not refresh portable skills: {error}")
    count = sum(path.name == "SKILL.md" for path in files)
    print(f"{count} portable skills from {revision}.")


if __name__ == "__main__":
    main()
