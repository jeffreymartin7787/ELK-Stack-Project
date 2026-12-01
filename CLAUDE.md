# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an Ansible-automated ELK Stack deployment project for an Azure cloud network. It provisions a monitored, load-balanced DVWA (D*mn Vulnerable Web Application) environment using Docker containers, with centralized log and metric collection via the ELK stack.

## Network Architecture

All machines run Linux. SSH access flows only through the Jump Box (Job-Provisioner), which also serves as the Ansible control node.

| Machine         | Role               | IP         |
|-----------------|--------------------|------------|
| Job-Provisioner | Jump Box / Ansible | 10.1.0.4   |
| Web-1           | DVWA webserver     | 10.1.0.5   |
| Web-2           | DVWA webserver     | 10.1.0.6   |
| Elk Machine     | ELK monitoring     | 10.2.0.4   |

- Web-1 and Web-2 are not publicly accessible — only reachable from the jump box.
- The ELK machine exposes Kibana (HTTP) externally and is accessible from 23.240.222.177.
- The Ansible inventory file (`ansible hosts`) groups machines as `[webservers]` and `[elk]`.

## Deployment Workflow

All playbooks run from the Jump Box after SSH-ing in. Beats config files must be placed in `/etc/ansible/files/` on the control node before running beats playbooks.

```bash
# Deploy DVWA containers on Web-1 and Web-2
ansible-playbook ansible_config.yml

# Deploy ELK stack container on the ELK machine
ansible-playbook Elk-playbook.yml

# Deploy Filebeat on webservers (requires filebeat-config.yml in /etc/ansible/files/)
ansible-playbook filebeat-playbook.yml

# Deploy Metricbeat on webservers (requires metricbeat-config.yml in /etc/ansible/files/)
ansible-playbook metricbeat-playbook.yml
```

Verify Kibana is reachable at `http://[ELK-VM-IP]:5601/app/kibana` after ELK deployment.

## Playbook Responsibilities

- **`ansible_config.yml`** — Configures webservers: installs Docker, pip3, Docker Python module, and launches the `cyberxsecurity/dvwa` container on port 80.
- **`Elk-playbook.yml`** — Configures the ELK VM: installs Docker stack, sets `vm.max_map_count=262144` (required for Elasticsearch), and launches `sebp/elk:761` on ports 5601 (Kibana), 9200 (Elasticsearch), 5044 (Logstash).
- **`filebeat-playbook.yml`** — Downloads and installs Filebeat 7.4.0 on webservers, copies the config from `/etc/ansible/files/filebeat-config.yml`, enables the `system` module, and starts the service.
- **`metricbeat-playbook.yml`** — Same pattern for Metricbeat 7.4.0: copies from `/etc/ansible/files/metricbeat-config.yml`, enables the `docker` module, and starts the service.

## Configuration Files

- **`ansible hosts`** — Ansible inventory. Add new webservers under `[webservers]` or a new ELK server under `[elk]`. All hosts use `ansible_python_interpreter=/usr/bin/python3`.
- **`ansible_host.config`** — Ansible main config. The only active setting is `remote_user = sysadmin`.
- **`filebeat-config.yml`** — Filebeat ships logs to Elasticsearch at `10.2.0.4:9200` and dashboards to Kibana at `10.2.0.4:5601`. Update these IPs if the ELK machine changes.
- **`metricbeat-config.yml`** — Metricbeat Kibana host is set to `10.0.0.12:5601` (note: this appears inconsistent with the ELK machine IP of `10.2.0.4` — verify before deploying).

## Key Conventions

- Remote user for all playbooks is `sysadmin` (set globally in `ansible_host.config`; `Elk-playbook.yml` also sets `remote_user: sysadmin` explicitly).
- All playbooks use `become: true` to run tasks as root.
- Beats are installed via `.deb` packages (not apt), so the download URL version (`7.4.0`) must match the config version.
- The `filebeat-config.yml` has a placeholder password (`changeme`) for the Elasticsearch output — this must be updated before deployment.
