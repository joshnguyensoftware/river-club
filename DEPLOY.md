# Deploying River Club on GitHub Pages

River Club is a terminal game. The release page is a static download site: no
database, no auth, no secrets, no server logic. The online dealer is a separate
process from this site. Stamp its hostname into the published game with
`python3 build_release.py --online-host HOST`.

## Requirements

- Visibility: **Public**. The installer and the game fetch files with `curl`
  and Python: no browser, no cookies. Nothing may require sign-in or a
  JavaScript or bot challenge.
- The site is `https://joshnguyensoftware.github.io/river-club`. Build with
  that URL, which is stamped into the game so it can update itself. Python
  3.10+, standard library only:

      python3 build_release.py --update-url https://joshnguyensoftware.github.io/river-club

- Serve the contents of `dist/publish/` at the site root, byte for byte. Do not
  minify, rewrite, or rename anything. `river-club` has no extension and is
  binary. `dist/` is gitignored, so commit a copy of the output as `public/`.
- Keep the page in `site/index.html` as it is.
- GitHub Pages must publish the `gh-pages` branch, whose root is the contents
  of `public/`, including `.nojekyll`.

## Layout in this repo

`public/` is a committed copy of `dist/publish/`. After each build, refresh
the copy:

    rm -rf public && cp -r dist/publish public && touch public/.nojekyll

`vercel.json` still serves `public/` for the Grok Build app at
`https://river-club.apps.grok.bot`. Keep that app publishing the same files
until installed 1.2.0 copies have updated. Those copies still check the Grok
URL; 1.2.1 and later check GitHub Pages.

## Before publishing

    python3 -W error::ResourceWarning -m unittest

## After publishing

Check without signing in:

    H=https://joshnguyensoftware.github.io/river-club
    curl -fsS $H/latest.json
    curl -fsS $H/river-club | sha256sum        # equals "sha256" above
    curl -fsS $H/get.sh | grep joshnguyensoftware.github.io
    curl -fsSI $H/get.ps1 | grep -i content-type
    curl -fsSI $H/River-Club-Setup.cmd
