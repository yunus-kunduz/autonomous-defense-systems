# Security Policy

## Supported versions

This repository is a research prototype. Security fixes are applied to the `main` branch;
no long-term support branch is currently maintained.

## Reporting a vulnerability

Please do not open a public issue for a vulnerability that could enable unsafe actuation,
credential exposure, or remote control of hardware.

Report privately to the repository owner through GitHub's private vulnerability reporting
or the contact listed in `CITATION.cff`. Include:

- the affected project and file;
- steps to reproduce;
- whether hardware, credentials, or safety limits are involved;
- any suggested mitigation.

You should receive an acknowledgement within a reasonable period. Please allow time for a
fix and coordinated disclosure.

## Credential handling

- Use placeholder values in committed configuration.
- Keep real Wi-Fi, Thinger.io, SinricPro, OTA, and MAVLink credentials in local
  environment files that are excluded by `.gitignore`.
- Rotate any credential that has ever been committed, even if the commit was later
  rewritten.
- Do not paste secrets into issues, pull requests, screenshots, or logs.

## Safety-relevant reports

A bug that can cause unintended payload arming, launcher discharge, motor spin-up, or
loss of failsafe behavior is treated as safety-critical. Stop hardware testing and use the
Safe/Arm procedures in the relevant project README until the issue is resolved.
