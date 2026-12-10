import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pure_xml_to_md.py"
spec = importlib.util.spec_from_file_location("pure_xml_to_md", SCRIPT)
conv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(conv)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<req_document xmlns="req_document.xsd">
<title>Demo SRS</title>
<p id="1"><title>None</title>
  <p id="3.1"><title>Login</title>
    <text_body>The system shall
      lock the account.
      <itemize><item>after 5 failures</item></itemize>
    </text_body>
    <req id="7"><text_body>REQ-7: Password is required.</text_body></req>
  </p>
</p>
</req_document>
"""


def test_convert_keeps_structure_and_attribution(tmp_path):
    src = tmp_path / "demo.xml"
    src.write_text(XML, encoding="utf-8")
    md = conv.convert(src)
    assert md.startswith("# Demo SRS")
    assert "CC BY 4.0" in md and "demo.xml" in md
    assert "### 3.1 Login" in md
    assert "The system shall lock the account." in md
    assert "- after 5 failures" in md
    assert "> REQ-7: Password is required." in md
