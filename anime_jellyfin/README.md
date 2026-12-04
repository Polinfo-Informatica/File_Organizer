# Anime Jellyfin Organizer

Python 3.10+, standard library only. Open **INICIAR.cmd** for the central menu.

## Automatic organization

The organizer uses filename rules, not a list of supported anime. New titles and episodes do not need individual exceptions when their names can be parsed.

- Recognizes `S01E03`, `1x03`, `Title - 03`, `Title Episode 03`, `Title Ep03`, `Title 03`, fansub tags, release versions, ranges, Unicode, underscore separators and common technical suffixes.
- Recognizes season suffixes such as `Season 2`, `2nd Season`, `S2` and roman numerals II through VI. A `Season 02` parent can supply season information.
- Without a season marker, ordinary episode numbers use season 1, explicitly noted in the preview. This is a naming inference, not a verified catalog lookup.
- Matches existing series folders by normalized title and exact aliases found in standardized episode filenames. Multiple matches are reported for review rather than selected arbitrarily.
- A recognized new anime can create ONE direct folder named after the series under the Anime root. Episodes remain directly inside it; no Shows or Season hierarchy is created.
- A deliberately named existing anime parent is preserved when no other exact title match is available. Folder overrides must reference an existing direct anime folder.
- Clear movie markers or explicit movie rules route movies to the separately configured, existing Movies directory.

Examples:

    [Fansub] New Series - 03 [1080p].mkv
    -> Anime/New Series/New Series - S01E03 - 1080p [release-id].mkv

    [Fansub] New Series Season 2 - 01 [1080p].mkv
    -> Anime/New Series/New Series - S02E01 - 1080p [release-id].mkv

New directories are listed in the preview and created only during Apply. Use `--existing-folders-only` on the low-level plan command to retain the previous no-new-folders behavior.

## Companion files, including NFO

An episode/movie `.nfo` with exactly the same basename as the video moves to the same destination directory and receives the video's new basename. Its contents are preserved. `tvshow.nfo`, unrelated NFO files and shared metadata are not attached to arbitrary episodes.

Matching subtitles and external audio also follow the video, retaining language/track suffixes. For example:

    [G] New Series - 03.mkv
    [G] New Series - 03.nfo
    [G] New Series - 03.pt-BR.ass

All three share the new video basename after organization. The standalone image/NFO deletion option still permanently deletes NFO when explicitly chosen; it is not part of organization. Do not run that deletion option if you want to retain NFO.

## Uncertain files and exceptions

Every preview writes `logs/PENDENCIAS_ORGANIZACAO.txt`, listing unresolved relative file paths and the reason for each. This fixed-name report is refreshed on every preview; timestamped plan JSON and review CSV retain the corresponding snapshot. Bring this text file to the conversation to define exceptions. Uncertain videos and companions remain in their original locations.

Unnumbered files, specials, fractional episodes, possible absolute numbering above 50 without a season marker, numbered sequels, unknown arcs and conflicting folder matches require review. Filename syntax cannot establish catalog identity or TMDB/TVDB episode order.

`local_rules.json` is optional. Copy `rules.example.json` as a starting point. File rules under `files` use paths relative to Anime and support `series`, `season`, `episode`, `end_episode`, `provider_id`, `folder` or `type: movie` with `title` and optional `year`. Folder rules under `folders` support `series`, `season`, `episode_offset`, `provider_id`, `folder`. `skip: true` excludes an item. File rules take precedence. Previously customized rules are preserved.

## Central control

1. Preview organization and generate pending-file report.
2. Apply latest move plan.
3. Undo latest move journal.
4. Open reports.
5. Permanently delete images and NFO.
6. Remove empty directories.
7. Review/delete duplicate releases (higher resolution first, then known Erai-raws at equal resolution; unresolved ties stay for review).
8. Read-only audit of media and Jellyfin settings/logs.
9. Edit local settings.
10. Edit local rules.

On first interactive launch enter the existing Anime and Movies roots, or copy `local_settings.example.json` to `local_settings.json`. The customized local package already includes these paths. Personal settings, exceptions, fansub provenance and reports are excluded from Git.

    python run_local.py --action plan
    python run_local.py --action move --apply
    python run_local.py --action audit
    python run_local.py --action duplicates
    python run_local.py --action duplicates --apply
    python run_local.py --action empty --apply

Modifying CLI actions require `--apply`. Legacy cleanup launchers explicitly supply it. The interactive menu asks for APPLY, DELETE or UNDO. Generate a new plan after cleanup or editing exceptions.

## Moves and safety

Moves are same-filesystem renames with no video copy fallback, no media backups and no content hashes. Release IDs derive from pathname text only. Each file is checked by size/time/identity; destinations are never overwritten. Planned new directories are restricted to direct children of Anime. Links/junctions are rejected or skipped.

Pause torrent downloads and Jellyfin scans before Apply. Journals record moves for undo, including NFO and subtitles. Undo returns files to original paths; newly created empty directories can subsequently be removed using option 6. Cleanup deletions are permanent and cannot be restored by move undo. Reports and journals contain metadata, not media backups.

Old version-1 plans remain rejected. Version-2 existing-folder plans are supported; generate a fresh version-3 plan for the new behavior. Legacy explicit copy/hardlink modes are retained only in the low-level interface and cannot create new anime directories.

The audit reads selected library flags and the latest log without changing Jellyfin settings or reading its database. It reports names needing review, duplicate episode groups, metadata leftovers and extraction errors. NFO saving and trickplay generation settings may recreate deleted files; adjust them in Jellyfin if needed.

## Tests

    python -m unittest discover -s . -v

Tests cover parsing, new series without exceptions, aliases, ambiguous cases, preview without mutation, directory boundaries, fast moves/undo, NFO/subtitle association, duplicate preference and cleanup. Hardlink tests can be skipped on restricted hosts.
