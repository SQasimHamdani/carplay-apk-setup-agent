"""The commands written in the docs must exist, and the docs must not break the project's own rules."""
import re
import shlex
from pathlib import Path

from panelctl.cli import _parser

ROOT = Path(__file__).resolve().parents[1]
DOCS = [ROOT / "README.md", ROOT / "AGENTS.md", ROOT / "docs" / "GUIDE.md", ROOT / "docs" / "CONNECTING.md",
        ROOT / "docs" / "TROUBLESHOOTING.md", ROOT / "skills" / "carplay-apk-setup" / "SKILL.md"]


def commands_in(text):
    return [m.group(1).strip() for m in re.finditer(r"`python panelctl\.py ([^`]*)`", text)] + \
           re.findall(r"^python panelctl\.py (.+)$", text, flags=re.MULTILINE)


def test_every_documented_command_parses():
    seen = 0
    for path in DOCS:
        for command in commands_in(path.read_text(encoding="utf-8")):
            if command.startswith("..."):  # the playbook's own "python panelctl.py ..." phrasing, not a command
                continue
            command = command.split(" : ")[0].split(" (")[0].replace("YOUR_ASSISTANT_SKILLS_FOLDER", "skills")
            command = re.sub(r"\bDRIVE\b", "E:/", command).replace("FOLDER", "skills").replace("PATH", "adb")
            _parser().parse_args(shlex.split(command.replace("\\", "/")))
            seen += 1
    assert seen >= 20


def test_no_contributor_credits_or_secrets_in_public_files():
    # Naming assistants is allowed (owner decision); crediting one as author or contributor is not.
    banned = ("co-authored-by", "generated with", "api_key", "password=")
    for path in [*ROOT.rglob("*.md"), *ROOT.rglob("*.py"), *ROOT.rglob("*.json"), *ROOT.rglob("*.yml")]:
        if ".git" in path.parts or path.name == "test_docs.py":
            continue
        text = path.read_text(encoding="utf-8").lower()
        assert not [word for word in banned if word in text], path


def test_skill_has_frontmatter():
    text = (ROOT / "skills" / "carplay-apk-setup" / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: carplay-apk-setup\ndescription: ")
