# Public package check

The check covers the project’s public files, the unpacked contents of the
executable and the `SkelloMoney-GitHub.zip` archive.

- The real `.env`, sessions and manual shifts were moved to the application’s private data folder.
- The Python environment, caches and build logs are outside the project.
- Public sources and resources do not contain the personal Skello link, the user profile path or the Git author email addresses searched for.
- The executable was inspected, including its internal Python archives: the same private data was not detected.
- The archive follows an explicit file list; a SHA-256 manifest describes its contents.
- The archive contains no `.git`, history or Git author metadata. The original local repository keeps its history: use the archive to create a fresh public repository.

This check is only valid for the files prepared here. Any new save, screenshot,
attachment or change must be checked before sharing. `prepare_release.py`
verifies the sources and rebuilds the public package from the allowed list; it
does not replace a thorough inspection of new executables. Screenshots of real
schedules must not be added to the repository.
