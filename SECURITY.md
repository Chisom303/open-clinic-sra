# Security Policy

## Our design commitment

The browser app (https://chisom303.github.io/open-clinic-sra/) runs entirely
in the user's browser. Assessment answers are stored only on the user's device
and are never transmitted to any server operated by this project. Any change to
the browser app that would send answers off-device will not be accepted.

The optional Streamlit version (`streamlit/`) runs on a server by design. It
keeps answers in memory for the user's session only. Any change that would
store, log or send answers anywhere else will not be accepted.

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

Email **Aloziechisom23@gmail.com** with:

- a description of the issue and its impact,
- steps to reproduce, and
- any suggested fix.

You'll receive an acknowledgment within 5 business days. We'll credit
reporters in the release notes unless you prefer to remain anonymous.

## Scope

In scope: the web app, the Streamlit app, the scoring engines, report
generation, and any build or CI configuration in this repository.

Out of scope: the accuracy of regulatory content (please open a normal issue
labeled `accuracy` instead).
