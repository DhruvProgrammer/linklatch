# Security Policy

## Supported versions

Security fixes are applied to the latest release and the `main` branch.

| Version | Supported |
| --- | --- |
| 0.1.x | Yes |
| Older | No |

## Reporting a vulnerability

Please do not open a public issue for a security-sensitive report. Use GitHub's private vulnerability reporting on the [repository security page](https://github.com/DhruvProgrammer/linklatch/security/advisories/new), or contact the maintainer through the email listed in the project metadata.

Include:

- A clear description of the issue and its impact.
- A minimal reproduction.
- The affected version and operating system.
- Any suggested mitigation, if known.

You should receive an acknowledgement within seven days. Please allow time for a fix and coordinated disclosure before publishing details.

## Security model

LinkLatch is designed as a local, read-only checker:

- It does not fetch remote URLs.
- It does not execute scripts or commands found in documentation.
- It does not upload source files or reports.
- It resolves local paths as the current operating-system user.

As with any development tool, review the source and use it only on repositories you trust. Extremely large or deeply nested documents may consume memory and CPU; run CI with appropriate resource limits.