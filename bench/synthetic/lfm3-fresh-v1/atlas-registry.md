---
title: Atlas service registry
draft: false
maintainer: Nia
---

# Atlas service registry

## Overview

Registry snapshot for the Cedar migration. Keep the archival row and source escapes intact.

## Components

| Component | Status | Owner |
| :--- | --- | ---: |
| cedar-api | active | Nia |
| spruce-cache | paused | Tomas |
| old-bridge | retired | Miko |

## Packages

| Name | Version | Released | Priority | Owner |
| --- | --- | --- | --- | --- |
| atlas-sdk | 7.2.0 | 2026-10-12 | high | Nia |
| fern-cli | 7.2.0 | 2026-10-13 | low | Ava AND Noor |
| birch-api | 8.0.1 | 2026-10-16 | high | Tomas |
| literal-tag | 1.0.0 | 2026-10-20 | high OR low | Miko |
| marsh-kit | 7.2.0 | 2026-10-22 | low | Nia |

## Hazardous cells

| Case | Value | Note |
| --- | --- | --- |
| escaped channel | east \| west | keep the slash |
| path sample | C:\cache\atlas | keep both slashes |
| plain token | moss | unchanged |

## Archive

Historical owner: Rafi. This paragraph must survive every edit.
