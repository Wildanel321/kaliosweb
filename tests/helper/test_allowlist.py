from __future__ import annotations

import json
import pytest

from kaliwebos_helper.server import dispatch_request
from kaliwebos_helper.validators import (
    ValidationError,
    validate_docker_ref,
    validate_network_target,
    validate_package_names,
    validate_unit_name,
)


def test_rejects_unknown_action() -> None:
    resp = dispatch_request(json.dumps({"action": "shell.exec", "params": {"cmd": "id"}}))
    assert resp["ok"] is False
    assert "Forbidden" in resp["error"]


def test_package_validation_blocks_injection() -> None:
    assert validate_package_names(["nmap", "gobuster", "sqlmap"]) == ["nmap", "gobuster", "sqlmap"]
    for bad in ["nmap;id", "$(whoami)", "-oAPT::Update::Pre-Invoke=id", "pkg name", ""]:
        with pytest.raises(ValidationError):
            validate_package_names([bad])


def test_unit_validation_blocks_protected_and_injection() -> None:
    assert validate_unit_name("ssh.service") == "ssh.service"
    assert validate_unit_name("kaliwebos-backend.service", allow_protected=True) == "kaliwebos-backend.service"
    with pytest.raises(ValidationError):
        validate_unit_name("kaliwebos-backend.service", allow_protected=False)
    with pytest.raises(ValidationError):
        validate_unit_name("ssh.service;rm -rf /")


def test_network_target_validation() -> None:
    assert validate_network_target("192.168.1.1") == "192.168.1.1"
    assert validate_network_target("scanme.nmap.org") == "scanme.nmap.org"
    for bad in ["-c 1 127.0.0.1", "127.0.0.1;id", "host$(id)", ""]:
        with pytest.raises(ValidationError):
            validate_network_target(bad)


def test_docker_ref_validation() -> None:
    assert validate_docker_ref("kali-lab_01") == "kali-lab_01"
    with pytest.raises(ValidationError):
        validate_docker_ref("-v /:/host")
