#!/usr/bin/env python3
"""
Config consistency validator for the ELK Stack Project.

This script tests something linters fundamentally cannot: that separate config
files agree with each other. Filebeat and Metricbeat each have their own copy
of the ELK server's IP address, which must match the actual host defined in the
Ansible inventory. A mismatch means the beat agents silently fail to ship logs.

Run with: python tests/validate_config.py
Exit code 0 = pass, 1 = one or more errors found.
"""

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
ANSIBLE_DIR = REPO_ROOT / "ansible"

# Canonical source of truth: who IS the ELK server?
INVENTORY_FILE = ANSIBLE_DIR / "ansible hosts"

# These configs must point to that same server
FILEBEAT_CONFIG = ANSIBLE_DIR / "filebeat-config.yml"
METRICBEAT_CONFIG = ANSIBLE_DIR / "metricbeat-config.yml"

errors = []
warnings = []


def fail(message):
    errors.append(f"  FAIL:  {message}")


def warn(message):
    warnings.append(f"  WARN:  {message}")


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def parse_elk_ip(inventory_path: Path) -> str | None:
    """Read the inventory and return the IP listed under [elk]."""
    in_elk_section = False
    for line in inventory_path.read_text().splitlines():
        line = line.strip()
        if line == "[elk]":
            in_elk_section = True
            continue
        if line.startswith("[") and in_elk_section:
            break
        if in_elk_section and line and not line.startswith("#"):
            return line.split()[0]  # IP is always the first token
    return None


def extract_endpoint_ips(config_text: str) -> list[str]:
    """
    Find every IP address used as a Kibana or Elasticsearch endpoint.

    Only inspects active (non-commented) lines so that example values left
    in comment blocks don't trigger false positives.
    """
    found = []
    for line in config_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Matches both:
        #   host: "10.0.0.12:5601"      (Kibana)
        #   hosts: ["10.0.0.12:9200"]   (Elasticsearch output)
        match = re.search(
            r'hosts?:\s+\[?"?(\d{1,3}(?:\.\d{1,3}){3}):\d+"?\]?', stripped
        )
        if match:
            found.append(match.group(1))
    return found


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_inventory_groups():
    """Both host groups must exist or the playbooks will silently do nothing."""
    content = INVENTORY_FILE.read_text()
    for group in ("[webservers]", "[elk]"):
        if group not in content:
            fail(f"Inventory '{INVENTORY_FILE.name}' is missing required group: {group}")


def check_endpoint_ips(config_path: Path, expected_ip: str):
    """Every active endpoint IP in the config must match the inventory's ELK IP."""
    config_text = config_path.read_text()
    found_ips = extract_endpoint_ips(config_text)

    if not found_ips:
        warn(f"{config_path.name}: no active endpoint IPs found - check that output is configured")
        return

    for ip in found_ips:
        if ip != expected_ip:
            fail(
                f"{config_path.name}: endpoint IP {ip!r} does not match "
                f"the ELK host in inventory ({expected_ip!r}). "
                f"The beat agent will fail to connect."
            )


def check_default_credentials(config_path: Path):
    """
    'changeme' is the Elastic default password and must never reach production.
    Catching it here is faster and more reliable than reviewing config files by eye.
    """
    if "changeme" in config_path.read_text():
        warn(
            f"{config_path.name}: contains default password 'changeme'. "
            f"Rotate this before deploying to a real environment."
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    print("=" * 50)
    print("  ELK Stack Configuration Validator")
    print("=" * 50)

    # Step 1: Inventory structure
    print("\n[1/4] Checking inventory group structure...")
    check_inventory_groups()

    # Step 2: Determine the ground-truth ELK IP from the inventory.
    #         Every other config must agree with this.
    print("[2/4] Resolving ELK server IP from inventory...")
    elk_ip = parse_elk_ip(INVENTORY_FILE)
    if elk_ip is None:
        fail(f"Could not find an IP in the [elk] section of '{INVENTORY_FILE.name}'")
    else:
        print(f"      ELK server IP: {elk_ip}")

    # Step 3: Beat configs must point to that same IP
    print("[3/4] Checking beat agent endpoint IPs...")
    if elk_ip:
        check_endpoint_ips(FILEBEAT_CONFIG, elk_ip)
        check_endpoint_ips(METRICBEAT_CONFIG, elk_ip)

    # Step 4: Credentials audit
    print("[4/4] Auditing credentials...")
    check_default_credentials(FILEBEAT_CONFIG)
    check_default_credentials(METRICBEAT_CONFIG)

    # Report
    print()
    if warnings:
        print("Warnings (won't fail the build, but should be addressed):")
        for w in warnings:
            print(w)
        print()

    if errors:
        print(f"Errors ({len(errors)} found):")
        for e in errors:
            print(e)
        print("\nResult: FAILED")
        sys.exit(1)
    else:
        suffix = f" ({len(warnings)} warning(s))" if warnings else ""
        print(f"Result: PASSED{suffix}")


if __name__ == "__main__":
    main()
