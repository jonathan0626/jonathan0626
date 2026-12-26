# Portfolio link checker

Catch broken project buttons after a repository rename, a Pages change or a missing release download. The checker reads the profile README directly, so there is no separate list of links to maintain.

## Run a live check

From the repository root, use Python 3.10 or newer.

```sh
python tools/check_gallery.py
```

The tool uses the public GitHub REST API to look up repositories owned by `jonathan0626` and releases linked from the gallery. It also visits each matching GitHub Pages project root. No token or package installation is needed.

| Button | What the checker verifies |
| --- | --- |
| Project | The exact repository name appears in the owner's public catalog. |
| Demo | Pages is enabled, the project URL matches the repository homepage and the site returns a nonempty HTML response without a redirect. |
| Release | The linked tag resolves to the same URL and includes an uploaded, nonempty asset. |
| Latest download | The latest release includes an uploaded, nonempty file with the exact name from the button. |

A failed check prints the affected URL or API error and exits with status 1. If GitHub limits anonymous requests or a network call times out, retry before changing the link. The tool skips other owners, external sites and in-page section checks. It does not run the demos or download release files.

## Run the offline checks

```sh
python tools/check_profile.py
python -m unittest discover -s tools
```

These checks run on pushes and pull requests. They validate local artwork, markup and the checker's behavior against sample API responses. Live checks run only when requested.
