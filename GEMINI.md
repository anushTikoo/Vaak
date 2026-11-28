# Project Guidelines & Safety Rules

## Host System & Network Security Guidelines

- **Never Modify System Firewalls**: Under no circumstances should you run commands that alter system firewall rules or network filtering tables (e.g., `firewall-cmd`, `ufw`, `iptables`, `nftables`, `pfctl`).
- **Network & Port Accessibility**: If a service (such as Metro bundler or a dev server) cannot be reached by external devices due to network or firewall restrictions:
  1. Recommend non-invasive application-level solutions (such as tunneling with `--tunnel`).
  2. Inform the user of the required port/protocol so they can configure their firewall manually if they choose to do so.
