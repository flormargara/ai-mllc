from importlib.metadata import version

import pytest

from mllc_claude.provision import main


def test_version_flag_reports_the_installed_version(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"mllc-claude {version('mllc-claude')}"
