---
title: Cedar operations handbook
draft: false
maintainer: Nia
---

# Cedar operations handbook

## Checklist

- inspect ingress
  - record active region
- rotate token
- publish handoff

## Tasks

- [x] validate backup
- [ ] notify on-call
  - [ ] capture smoke log

## Install

Use the signed package.

```text
## Example heading, not structure
- example item
```

## Runbook

Check the queue age before scaling.

## Environments

Production hosts

| Host | Region | Size |
| --- | --- | --- |
| cedar-prod | eu-north-1 | c7g.large |

Staging hosts

| Host | Region | Size |
| --- | --- | --- |
| cedar-stage | eu-north-1 | t4g.small |

Scratch hosts

| Host | Region | Size |
| --- | --- | --- |
| cedar-scratch | ap-south-2 | t4g.nano |

## Hosts

| Host | Region | Size |
| --- | --- | --- |
| moss-1 | eu-north-1 | c7g.large |
| moss-2 | ap-south-2 | t4g.small |
| moss-3 | eu-north-1 | c7g.xlarge |
